"""Download the selected public CDX records as raw Wayback responses, by digest."""

import argparse
import base64
import hashlib
import json
import ssl
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx

from collect import FIELDS, HOME, alias, cached, store


def replay(row):
    return "https://web.archive.org/web/" + row[1] + "id_/" + row[2]


def records(folder):
    groups = defaultdict(list)
    files = [folder] if folder.is_file() else sorted(folder.glob("*.json"))
    for p in files:
        lines = json.loads(p.read_text())
        if (
            isinstance(lines, list)
            and lines
            and lines[0] == ["original", "timestamp", "statuscode", "digest"]
        ):
            lines = [["urlkey", "timestamp", "original"]] + [
                [urlsplit(url).path, ts, url, "", code, digest]
                for url, ts, code, digest in lines[1:]
            ]
        if (
            not lines
            or not isinstance(lines, list)
            or not isinstance(lines[0], list)
            or lines[0][:3] != ["urlkey", "timestamp", "original"]
        ):
            continue
        for row in lines[1:]:
            url = urlsplit(row[2])
            if (
                row[4] != "200"
                or len(row[5]) != 32
                or url.hostname not in ("www.century.st", "century.st")
            ):
                continue
            if url.path.lower().startswith(
                ("/dic/", "/fc/members", "/fc/dirgate", "/fc/join/", "/admin")
            ):
                continue
            if url.query and not public_board(url):
                continue
            if url.path.endswith((".cgi", ".php")) and not url.path.startswith(("/bbs/", "/bbs2/")):
                continue
            if row not in groups[row[5]]:
                groups[row[5]].append(row)
    return groups


def public_board(url):
    if url.path not in ("/bbs/index.cgi", "/bbs/ibbsk.cgi", "/bbs2/cf.cgi"):
        return False
    params = parse_qs(url.query)
    if url.path in ("/bbs/index.cgi", "/bbs/ibbsk.cgi") and url.query == "mode=ran&no=0":
        return True  # Historical public 発言ランク view linked from the BBS menu.
    return params.get("mode", [""])[0] in ("", "man", "al2", "all", "alk", "res")


def thread_id(url):
    values = parse_qs(url.query)
    mode = values.get("mode", [""])[0]
    if mode in ("all", "res", "al2"):
        tid = values.get("namber", values.get("nam", [""]))[0]
        if tid.isdecimal():
            return (url.path, tid, values.get("KLOG", [""])[0])


def size_key(row):
    # Later BBS responses are sometimes empty reply forms. Prefer a
    # longer archived version, retaining the capture timestamp as a tie break.
    return (int(row[6]) if len(row) > 6 and row[6].isdecimal() else 0, row[1])


def selection(groups, live):
    # Avoid duplicate per-message reply links within one archived page.
    topics = defaultdict(list)
    jobs = []
    for group in groups.values():
        row = group[0]
        url = urlsplit(row[2])
        key = thread_id(url)
        if key:
            # Replies may span several result pages under the same thread number.
            start = parse_qs(url.query).get("RES", ["1"])[0].split("-")[0]
            topics[key + (start,)].extend(group)
            continue
        if not url.query and live:
            source = live / alias(HOME + url.path.lstrip("/"))
            if (
                source.exists()
                and base64.b32encode(hashlib.sha1(source.read_bytes()).digest()).decode() == row[5]
            ):
                continue
        jobs.append(group)
    for variants in topics.values():
        # CDX indexes overlap. Try each distinct replay only once.
        by_link = {replay(r): r for r in sorted(variants, key=size_key)}
        jobs.append(sorted(by_link.values(), key=size_key, reverse=True))
    return jobs


def priority(row):
    path = urlsplit(row[2])
    if thread_id(path):
        return 5 if path.path == "/bbs/ibbsk.cgi" else 4
    if path.query or path.path.startswith(("/chat/", "/aichat/", "/bbs/", "/bbs2/")):
        return 0
    return 2 if path.path == "/indexa.shtml" else 1


def retrieve(client, dest, rows):
    unique = {replay(r): r for r in rows}
    checks = sorted(unique.values(), key=size_key, reverse=True)[:2]
    for row in checks:
        if cached(dest, replay(row)):
            return
        address = replay(row)
        try:
            r = client.get(address)
            if r.status_code in (429, 503):
                (dest / "pause").write_text(r.headers.get("retry-after", "60"))
                print("PAUSE", r.status_code, flush=True)
                return
            if r.status_code == 200:
                fingerprint = base64.b32encode(hashlib.sha1(r.content).digest()).decode()
                if fingerprint == row[5]:
                    headers = {k: v for k, v in r.headers.items() if k in FIELDS}
                    store(dest, address, r.content, 200, headers)
                    print("OK", row[1], row[0][:90], len(r.content), flush=True)
                    return
            print("SKIP", r.status_code, address[:145], len(r.content), flush=True)
        except httpx.HTTPError as e:
            print("ERROR", str(e)[:80], flush=True)
        time.sleep(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cdx", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--live", type=Path)
    parser.add_argument("--threads-only", action="store_true")
    parser.add_argument("--max-priority", type=int, default=2)
    args = parser.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)
    jobs = selection(records(args.cdx), args.live)
    if args.threads_only:
        jobs = [group for group in jobs if thread_id(urlsplit(group[0][2]))]
    print("Selected", len(jobs), flush=True)
    with (
        httpx.Client(verify=ssl.create_default_context(), timeout=30) as client,
        ThreadPoolExecutor(max_workers=4) as pool,
    ):
        tasks = []
        for group in sorted(
            jobs, key=lambda g: (priority(g[0]), -size_key(g[0])[0], -int(g[0][1]))
        ):
            if priority(group[0]) > args.max_priority or (args.dest / "pause").exists():
                break
            if cached(args.dest, replay(group[0])):
                continue
            if len(tasks) == 4:
                tasks.pop(0).result()
            tasks.append(pool.submit(retrieve, client, args.dest, group))
            time.sleep(0.72)
        for future in tasks:
            future.result()

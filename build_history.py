"""Offline historical editions and a separate catalogue for the two collections."""

import argparse
import base64
import gzip
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha1, sha256
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlsplit

from lxml import html

from archived_banner import banner_bitmap, is_banner
from build_site import ATTR, body_for, convert, pack, read_cache, write
from collect import HOME, alias, charset
from dictionary_archive import dictionary_page
from history import thread_id


def original(address, meta=None):
    if meta and "common_crawl" in meta:
        return meta["capture_utc"], meta["original_url"]
    stamp, url = address.split("/web/")[1].split("id_/", 1)
    return stamp, url


def key(url):
    u = urlsplit(url)
    host = u.hostname or ""
    if host == "century.st":
        host = "www.century.st"
    return host, u.path or "/", tuple(sorted(parse_qsl(u.query, keep_blank_values=True)))


def time_value(stamp):
    return datetime.strptime(stamp, "%Y%m%d%H%M%S").toordinal()


def topic(url):
    u = urlsplit(url)
    thread = thread_id(u)
    if thread:
        start = parse_qs(u.query).get("RES", ["1"])[0].split("-")[0]
        return thread[:2] + (start, parse_qs(u.query).get("no", ["0"])[0])


def file_for(address, meta, *, render_banners=False):
    stamp, url = original(address, meta)
    if render_banners and is_banner(url):
        return f"_history/{stamp}-{alias(address)[:12]}-bitmap.jpg"
    mime = meta["headers"].get("content-type", "").split(";")[0]
    suffix = {
        "image/gif": "gif",
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/x-icon": "ico",
        "image/vnd.microsoft.icon": "ico",
        "text/html": "html",
        "text/css": "css",
        "application/pdf": "pdf",
    }.get(mime, "bin")
    if url.endswith("/robots.txt"):
        suffix = "txt"
    return f"_history/{stamp}-{alias(address)[:12]}.{suffix}"


def category(url, past):
    path = urlsplit(url).path
    if past:
        if path in ("/", "/indexa.shtml", "/index.shtml", "/b.htm"):
            return "历代首页"
        if path.startswith("/dic/"):
            return "川嶋あい辞典"
        if path.startswith("/bbs/"):
            return "先取りBBS" if parse_qs(urlsplit(url).query).get("no") == ["1"] else "aibbs"
        if path.startswith("/bbs2/"):
            return "问答板"
        if path.startswith(("/chat/", "/aichat/")):
            return "聊天室"
        return "其他旧页"
    if re.fullmatch("/l[0-9]{6}.*[.]htm", path):
        return "演出"
    if re.fullmatch("/s[0-9]+[.]htm", path):
        return "歌曲"
    if path.startswith(("/g_", "/goods")):
        return "周边"
    if path.startswith(("/fc/", "/fc_", "/i/")):
        return "歌迷会与手机版"
    if path.startswith(("/p-", "/disco")):
        return "活动与唱片"
    return "其他页面"


def title_for(original_url, data, archived):
    path = urlsplit(original_url).path
    labels = {
        "/": "Century",
        "/indexa.shtml": "Century · 首页正文",
        "/b.htm": "导航",
        "/index.shtml": "Century",
        "/disco.shtml": "DISCOGRAPHY",
        "/aimania.shtml": "AIMANIA",
        "/about.shtml": "このサイトについて",
        "/prof.shtml": "PROFILE",
        "/bbsmenu.shtml": "BBS",
        "/pastinfo.htm": "更新情報",
        "/i/index.htm": "モバイル Century",
    }
    if path in labels:
        return labels[path]
    if not data.strip():
        return path.lstrip("/")
    doc = html.fromstring(data.decode(charset(data), "replace"))
    for part in doc.xpath("//script|//style|//noscript|//form|//noframes"):
        part.drop_tree()
    label = doc.findtext(".//title", "").strip()
    if not label:
        label = " ".join(doc.itertext())
    label = " ".join(
        label.replace("[an error occurred while processing this directive]", "").split()
    )
    if archived and path.startswith("/bbs") and not doc.findtext(".//title", "").strip():
        label = "BBS"
    return label[:88] or path.lstrip("/")


def build_2003(past, out, cdx, by_url, today):
    """Reassemble the three parts using the original November 2003 CDX checksums."""
    date = time_value("20031121123300")
    slots = {"/": "2003/index.html", "/indexa.shtml": "2003/indexa.html", "/b.htm": "2003/b.htm"}
    origins = {}
    links = {key("https://www.century.st" + path): filename for path, filename in slots.items()}
    links[key(HOME + "index.shtml")] = slots["/"]

    def resolve(dest, attr):
        k = key(dest)
        if k in links:
            return links[k]
        options = by_url.get(k, [])
        if options:
            return min(options, key=lambda x: abs(x[0] - date))[1]
        return today.get(k)

    for path, target in slots.items():
        record = min(
            (
                row
                for row in cdx[1:]
                if urlsplit(row[2]).path == path and not urlsplit(row[2]).query
            ),
            key=lambda row: row[1],
        )
        if not record[1].startswith("200311"):
            raise ValueError("Missing November 2003 index entry: " + path)
        matches = [
            addr
            for addr, (meta, _) in past.items()
            if meta["received_sha1_base32"] == record[5]
            and urlsplit(meta["original_url"]).path == path
        ]
        if not matches:
            raise ValueError("Missing content matching early index: " + path)
        src = min(matches)
        origins[path] = {
            "index_time_utc": record[1],
            "digest": record[5],
            "response": src,
            "file": target,
        }
        write(
            out / "site" / target,
            convert(body_for(past[src]), HOME + path.lstrip("/"), target, resolve, historical=True),
        )
    write(out / "archive" / "2003.json", json.dumps(origins, indent=2).encode())


def inert_board_link(match):
    if match[2].lower() == "href":
        raw = next(x for x in match.groups()[3:] if x is not None).strip()
        if raw.startswith("//") or re.match(r"[a-z][a-z0-9.+-]*:", raw, re.I):
            return match[1] + 'aria-disabled="true"'
    return match[0]


def build(past, out, save_warc=False, *, render_banners=False, linked_files=None):
    site = out / "site"
    live = json.loads((out / "archive" / "century.json").read_text())
    today = {key(m["url"]): m["file"] for m in live if m["status"] == 200 and m["size"]}
    if linked_files:
        today.update(linked_files)
    broken = {
        key(m["url"]): {
            "url": m["url"],
            "status": m["status"],
            "size": m["size"],
            "file": m["file"],
            "captures": [],
        }
        for m in live
        if m["url"].startswith(HOME) and (m["status"] != 200 or not m["size"])
    }
    names = {
        addr: file_for(addr, pair[0], render_banners=render_banners) for addr, pair in past.items()
    }
    by_url, threads = defaultdict(list), defaultdict(list)
    for addr in past:
        stamp, url = original(addr, past[addr][0])
        candidate = (time_value(stamp), names[addr])
        by_url[key(url)].append(candidate)
        if topic(url):
            threads[topic(url)].append(candidate)

    for options in [*by_url.values(), *threads.values()]:
        options.sort()
    entries = []
    for meta in live:
        name = meta["file"]
        if not meta["url"].startswith(HOME) or meta["status"] != 200 or not meta["size"]:
            continue
        if meta["headers"].get("content-type") != "text/html":
            continue
        if meta["url"].endswith(("/index.shtml", "/fc/index.shtml")):
            continue
        data = (site / name).read_bytes()
        entries.append(
            [
                category(meta["url"], False),
                "",
                name,
                title_for(meta["url"], data, False),
                meta["url"],
            ]
        )
    entries.sort(key=lambda item: (item[2] != "index.html", item[2]))

    unresolved = Counter()
    substitutions = Counter()
    previous = []
    for addr in sorted(past, reverse=True):
        stamp, url = original(addr, past[addr][0])
        date = time_value(stamp)
        file = names[addr]
        pair = past[addr]
        content = body_for(pair)
        pair[0]["original_url"] = url
        pair[0]["capture_utc"] = stamp
        pair[0]["received_sha1_base32"] = base64.b32encode(sha1(content).digest()).decode()

        def lookup(dest, attr, date=date):
            try:
                k = key(dest)
                matches = by_url.get(k, [])
                if not matches and k[0] == "www.century.st" and topic(dest):
                    matches = threads.get(topic(dest), [])
                if matches:
                    return min(matches, key=lambda x: abs(x[0] - date))[1]
                if k in today:
                    substitutions[k[1]] += 1
                    return today[k]
                if attr != "href" and k[0]:
                    unresolved[k[0] + k[1]] += 1
            except ValueError:
                pass
            return None

        if pair[0]["headers"].get("content-encoding") == "gzip":
            # The 2025 frameset's CDX digest covers the encoded transfer. Only
            # decompress for rendering, after recording the actual wire digest.
            content = gzip.decompress(content)
            if (
                len(content) != pair[0]["decoded_size"]
                or sha256(content).hexdigest() != pair[0]["decoded_sha256"]
            ):
                raise ValueError("Unexpected decoded payload " + addr)
        if file.endswith(".html"):
            if urlsplit(url).path == "/dic/index.cgi":
                # The archive preserved the dictionary CGIs without an encoding.
                # Its parent frame declares EUC-JP. Do not apply the main BBS
                # Shift_JIS default to the archived dictionary.
                content = dictionary_page(content)
            title = title_for(url, content, True)
            content = convert(content, url, file, lookup, historical=True)
            if "common_crawl" in pair[0] and urlsplit(url).path.startswith("/bbs/"):
                # Keep the text, but disarm external links on these late,
                # spam-filled boards. The WARC still contains the full HTML.
                content = ATTR.sub(inert_board_link, content.decode("latin1")).encode("latin1")
        elif file.endswith("-bitmap.jpg"):
            content, name = banner_bitmap(content)
            title = f"川嶋あい「{name}」宣传图 · Flash 内嵌 JPEG（静态提取）"
        else:
            title = urlsplit(url).path.lstrip("/")
        issue = broken.get(key(url))
        if issue:
            issue["captures"].append({"utc": stamp, "file": file, "url": addr})
        previous.append([category(url, True), stamp, file, title, url, bool(issue)])
        write(site / file, content)
    write(out / "archive/recovery.json", json.dumps(list(broken.values()), indent=2).encode())
    cdx = json.loads((out / "archive/sources.cdx.json").read_text(encoding="utf-8"))
    build_2003(past, out, cdx, by_url, today)
    previous.sort(key=lambda row: row[1], reverse=True)
    entries.extend(previous)
    write(site / "archive.html", Path(__file__).with_name("catalogue.html").read_bytes())
    # Data is assigned locally so the index also works when opened without a server.
    script = (
        "window.centuryRecords="
        + json.dumps(entries, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    write(site / "_assets/catalogue.js", script.encode())
    report = {
        "counts": Counter(row[0] for row in entries),
        "archive_files": len(past),
        "historical_embeds_unavailable": unresolved,
        "historical_links_to_current_site": substitutions,
    }
    write(
        out / "archive" / "history-report.json",
        json.dumps(report, ensure_ascii=False, indent=2).encode(),
    )
    if save_warc:
        hashes = {"https://web.archive.org/web/" + r[1] + "id_/" + r[2]: r[5] for r in cdx[1:]}
        for url, (meta, _) in past.items():
            meta["cdx_sha1"] = hashes[url]
            if meta["cdx_sha1"] != meta["received_sha1_base32"] and not meta.get("corroborated_by"):
                raise ValueError("CDX mismatch " + url)
        pack(past, out / "archive" / "history.warc.gz", names)
    print(report["counts"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caches", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, default=Path("."))
    parser.add_argument("--pack", action="store_true")
    args = parser.parse_args()
    build(read_cache(*args.caches), args.out, args.pack)

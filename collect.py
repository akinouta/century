"""Collect linked public Century material, keeping the exact response bodies."""

import argparse
import hashlib
import json
import re
import ssl
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote, urldefrag, urljoin, urlsplit

import httpx
from lxml import html

HOME = "https://www.century.st/"
XREA = "https://cache1.value-domain.com/xrea_header.js"
BANNER = "https://www.value-domain.com/assets/img/guide/setregist/bnr_xrea.png"
HEADERS = {
    "Accept-Language": "ja-JP,ja;q=0.9",
    "Accept-Encoding": "identity",
    "User-Agent": "CenturyPreservation/1.0 (personal offline archival copy)",
}
FIELDS = {
    "date",
    "content-type",
    "last-modified",
    "etag",
    "location",
    "expires",
    "content-language",
    "cache-control",
    "content-disposition",
}


def normalize(base, value):
    value = value.strip().replace("\\", "/")
    try:
        url = urlsplit(urldefrag(urljoin(base, value)).url)
        if url.scheme not in ("http", "https") or url.netloc.lower() not in (
            "www.century.st",
            "century.st",
        ):
            return None
        path = quote(url.path.lstrip("/"), safe="/:@!$&'()*+,;=-._~%")
        return HOME + path + ("?" + url.query if url.query else "")
    except ValueError:
        return None


def allowed(url):
    relative = url.removeprefix(HOME)
    if relative.lower().startswith(("fc/members", "fc/dirgate", "dic/")):
        return False
    if "?" in relative or ".cgi" in relative.lower():
        return relative in ("bbs/index.cgi?no=1", "bbs2/cf1.cgi")
    return True


def alias(url):
    return hashlib.sha256(url.encode()).hexdigest()


def store(folder, url, body, status, headers):
    key = folder / alias(url)
    meta = {
        "url": url,
        "status": status,
        "headers": headers,
        "size": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    key.write_bytes(body)
    tmp = key.with_suffix(".tmp")
    tmp.write_text(json.dumps(meta, ensure_ascii=False))
    tmp.replace(key.with_suffix(".json"))
    return meta


def cached(folder, url):
    dest = (folder / alias(url)).with_suffix(".json")
    if dest.is_file():
        return json.loads(dest.read_text())


def fetch(client, folder, url):
    old = cached(folder, url)
    if old:
        return old
    for attempt in range(3):
        try:
            r = client.get(url)
            if r.status_code in (429, 502, 503, 504) and attempt < 2:
                wait = r.headers.get("retry-after", "3")
                time.sleep(int(wait) if wait.isdecimal() else 5)
                continue
            return store(
                folder,
                url,
                r.content,
                r.status_code,
                {k: v for k, v in r.headers.items() if k in FIELDS},
            )
        except httpx.HTTPError as err:
            if attempt == 2:
                return {"url": url, "error": str(err)}
            time.sleep(2)


def charset(body):
    m = re.search(rb'<meta\b[^>]*?charset=[\s"\']*([\w-]+)', body[:1500], re.IGNORECASE)
    if m and m[1].lower() in (b"utf-8", b"utf8"):
        return "utf-8"
    if m and m[1].lower() == b"euc-jp":
        return "euc_jp"
    return "cp932"


def links(meta, body):
    if 300 <= meta["status"] < 400:
        yield meta["headers"].get("location", ""), "redirect"
    if (
        meta["status"] != 200
        or "html" not in meta["headers"].get("content-type", "")
        or not body.strip()
    ):
        return
    page = html.fromstring(body.decode(charset(body), errors="replace"))
    for el, att, value, _ in page.iterlinks():
        if att != "action" and value and not value.startswith(("#", "mailto:")):
            yield value, el.tag
    for value in page.xpath("//select[@onchange]/option[@value]/@value"):
        if value.endswith((".htm", ".html", ".shtml")):
            yield value, "option"
    for el in page.xpath('//meta[translate(@http-equiv,"REFSH","refsh")="refresh"]'):
        match = re.search(r"url=([^;]+)", el.get("content", ""), re.IGNORECASE)
        if match:
            yield match[1].strip(" \"'"), "refresh"


def collect(folder, extra):
    folder.mkdir(parents=True, exist_ok=True)
    queue = deque()
    seen = set()

    def schedule(url):
        if (
            url
            and (url in (XREA, BANNER) or (url.startswith(HOME) and allowed(url)))
            and url not in seen
        ):
            queue.append(url)
            seen.add(url)

    for url in (HOME, XREA, BANNER, *extra):
        schedule(url)
    with (
        httpx.Client(headers=HEADERS, timeout=30, verify=ssl.create_default_context()) as client,
        ThreadPoolExecutor(max_workers=3) as pool,
    ):
        pending = deque()
        previous = 0
        while queue or pending:
            while queue and len(pending) < 3:
                url = queue.popleft()
                if not cached(folder, url):
                    time.sleep(max(0, previous + 0.33 - time.monotonic()))
                    previous = time.monotonic()
                pending.append(pool.submit(fetch, client, folder, url))
            meta = pending.popleft().result()
            url = meta["url"]
            print(
                len(seen) - len(queue) - len(pending),
                len(seen),
                meta.get("status", meta.get("error")),
                meta.get("size"),
                url,
                flush=True,
            )
            if "error" in meta:
                continue
            for value, _tag in links(meta, (folder / alias(url)).read_bytes()):
                schedule(normalize(url, value))
            if len(seen) > 10000:
                raise RuntimeError("Check scope before continuing beyond 10,000 URLs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("seeds", nargs="*")
    parser.add_argument("--seed-file", type=Path)
    args = parser.parse_args()
    if args.seed_file:
        args.seeds.extend(args.seed_file.read_text().splitlines())
    collect(args.folder, args.seeds)

"""Resume unresolved public Wayback captures in an isolated cache; no live forum requests."""

import argparse
import json
import ssl
import time
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit

import httpx

from build_site import body_for, read_cache
from collect import FIELDS, HEADERS, alias, store
from wayback import ROOT, digest, index

PRESERVE = FIELDS | {
    "memento-datetime",
    "x-archive-src",
    "x-archive-orig-date",
    "x-archive-orig-content-type",
    "x-archive-orig-last-modified",
}


def priority(row):
    url = urlsplit(row[2])
    q = parse_qs(url.query)
    size = int(row[6]) if row[6].isdigit() else 0
    if url.path == "/bbs2/cf.cgi" or url.path == "/bbs/ibbsk.cgi":
        rank = 0
    elif url.path != "/bbs/index.cgi":
        rank = 1
    elif not q.get("IN") and size >= 3000:
        rank = 2
    elif size >= 3000:
        rank = 3
    else:
        rank = 4
    return rank, -size, row[1]


def queue(outstanding, cache):
    rows = index()
    seen = set()
    retrieved = set()
    for source in (
        ROOT / "archive/history.json",
        ROOT / "supplement/additional.json",
        ROOT / "supplement/round2.json",
        ROOT / "supplement/round3.json",
        ROOT / "supplement/round5.json",
        ROOT / "supplement/round6.json",
    ):
        if not source.is_file():
            continue
        for meta in json.loads(source.read_text()):
            seen.add(meta["url"])
            retrieved.add(meta["received_sha1_base32"])
    for address, pair in read_cache(cache).items():
        seen.add(address)
        retrieved.add(digest(body_for(pair)))
    jobs = []
    for d, addresses in outstanding.items():
        if d in retrieved:
            continue
        candidates = []
        for address in addresses:
            record = rows[address]
            if address in seen or record[5] != d or record[3] == "application/x-shockwave-flash":
                continue
            if not address.startswith("https://web.archive.org/web/"):
                raise ValueError("Unexpected host")
            candidates.append((priority(record), address, record))
        if candidates:
            jobs.append(min(candidates))
    return sorted(jobs)


def request_forms(address, row=None):
    """Try the recorded replay and the public site's equivalent URL forms.

    Some Alexa records only replay with an explicit :80. Others resolve using
    the site's alternate www spelling. Neither a redirect nor a nearby timestamp
    is accepted, and every response must also match the indexed digest.
    """
    prefix, original = address.split("id_/", 1)
    site = urlsplit(original)
    yield address
    if site.scheme != "http" or site.hostname not in ("www.century.st", "century.st"):
        return
    other = "www.century.st" if site.hostname == "century.st" else "century.st"
    for host in (site.hostname, other):
        candidate = prefix + "id_/" + site._replace(netloc=host).geturl()
        if candidate != address:
            yield candidate
    # A few quotations replay only in CDX key order. Preserve case-sensitive
    # field names (IN) and empty parameters (page=) from the recorded URL.
    if row and site.path == "/bbs/index.cgi" and parse_qs(site.query).get("mode") == ["res"]:
        fields = parse_qsl(site.query, keep_blank_values=True)
        ordered = urlencode(sorted(fields, key=lambda item: item[0].lower()))
        if ordered != site.query and ordered.lower() == row[0].partition("?")[2]:
            for host in dict.fromkeys((site.hostname, site.netloc)):
                yield prefix + "id_/" + site._replace(netloc=host, query=ordered).geturl()


def fetch(cache, manifest, limit):
    cache.mkdir(parents=True, exist_ok=True)
    pending = queue(json.loads(manifest.read_text()), cache)
    print(len(pending), "pending digests", flush=True)
    failures = 0
    with httpx.Client(
        verify=ssl.create_default_context(), timeout=35, headers=HEADERS, follow_redirects=False
    ) as client:
        started = False
        for _, address, row in pending[:limit]:
            for request in request_forms(address, row):
                if started:
                    time.sleep(2)
                started = True
                try:
                    result = client.get(request)
                except httpx.HTTPError as e:
                    print("Network error", e, flush=True)
                    failures += 1
                    if failures >= 2:
                        return
                    break
                if result.status_code in (403, 429, 502, 503, 504):
                    print(
                        "Pause",
                        result.status_code,
                        result.headers.get("retry-after", ""),
                        flush=True,
                    )
                    return
                failures = 0
                stamp = result.headers.get("memento-datetime")
                if (
                    result.status_code != 200
                    or not stamp
                    or digest(result.content) != row[5]
                    or parsedate_to_datetime(stamp).strftime("%Y%m%d%H%M%S") != row[1]
                ):
                    print("Skip", result.status_code, request, flush=True)
                    continue
                headers = {key: value for key, value in result.headers.items() if key in PRESERVE}
                meta = store(cache, address, result.content, 200, headers)
                meta["requested_url"] = request
                (cache / (alias(address) + ".json")).write_text(json.dumps(meta))
                print("Saved", address, flush=True)
                break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--manifest", type=Path, default=ROOT / "website/unmatched.json")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    fetch(args.cache, args.manifest, args.limit)

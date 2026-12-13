"""Store additional public captures separately. Nothing here writes to the v0 archive."""

import argparse
import base64
import hashlib
import json
from collections import Counter, defaultdict
from email.utils import parsedate_to_datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from archival_matches import resolve_dates
from archived_banner import BANNERS, is_banner
from build_history import file_for, key, original
from build_site import body_for, pack, read_cache
from common_archive import load_common_archive
from history import records, replay
from quotes import verified
from restore import extract

ROOT = Path(__file__).resolve().parent


def digest(body):
    return base64.b32encode(hashlib.sha1(body).digest()).decode()


def index(root=ROOT):
    # v0 also covers several exact URLs for off-site campaign banners.
    dated = json.loads((root / "archive/sources.cdx.json").read_text())[1:]
    rows = {replay(r): r for r in dated}
    campaign = root / "supplement/round6.cdx.json"
    if campaign.is_file():
        # This off-site image was embedded by the public BBS on 515 pages.
        for row in json.loads(campaign.read_text())[1:]:
            if row[2:5] != ["http://bnr.dff.jp/ai/banner328_60_01.jpg", "image/jpeg", "200"]:
                raise ValueError("Unexpected campaign image")
            rows[replay(row)] = row
    for name in ("live-assets.json", "rankings.cdx.json"):
        for group in records(root / "supplement" / name).values():
            for row in group:
                address = replay(row)
                if address in rows and rows[address][5] != row[5]:
                    raise ValueError(f"Conflicting CDX records for {address}")
                rows[address] = row
    # Additional public search logs, help and chat views. Some source indexes
    # provide only URL, timestamp, HTTP status and digest.
    additional = root / "supplement/public-pages.cdx.json"
    for source in (additional, root / "supplement/round5.cdx.json"):
        if not source.is_file():
            continue
        for original_row in json.loads(source.read_text())[1:]:
            if source == additional:
                url, stamp, code, checksum = original_row
            else:
                _, stamp, url, _, code, checksum, _ = original_row
            parts = urlsplit(url)
            params = parse_qs(parts.query)
            mode = params.get("mode", [""])[0]
            # The site announced a switch to members only on 2007-04-27.
            # Only archived public reading and index pages before that day.
            dictionary = stamp < "20070427000000" and (
                parts.path in ("/dic/", "/dic/bg.gif", "/dic/zitenstyle.css", "/dic/zitentop.html")
                or (
                    parts.path == "/dic/index.cgi"
                    and params.get("action", [""])[0]
                    in ("", "view", "aiu_k", "aiu_i", "bun_i", "bun_k", "kosin_i", "kosin_k")
                    and params.keys() <= {"action", "data", "g"}
                )
            )
            public = (
                dictionary
                or parts.path in ("/bbs/isrch.cgi", "/bbs2/cfs.cgi")
                and mode in ("", "log")
                or parts.path == "/chat/color.php"
                and parts.query in ("color", "color2")
                or parts.path == "/fc/join/form2.shtml"
                and not parts.query
                or parts.path == "/bbs/ibbsk.cgi"
                and mode == "new"
                or parts.path == "/bbs2/cf.cgi"
                and mode in ("new", "n_w")
            )
            if (
                parts.hostname not in ("century.st", "www.century.st")
                or not public
                or code != "200"
                or len(checksum) != 32
            ):
                raise ValueError("Unexpected supplementary address")
            mime = {"/dic/zitenstyle.css": "text/css", "/dic/bg.gif": "image/gif"}.get(
                parts.path, "text/html"
            )
            row = ["", stamp, url, mime, code, checksum, "-"]
            if source != additional:
                if original_row[3] != mime:
                    raise ValueError("Unexpected MIME type for " + url)
                row = original_row
            address = replay(row)
            if address in rows:
                raise ValueError("Duplicate public page")
            rows[address] = row
    return rows


def validate(entry, row):
    meta, _ = entry
    body = body_for(entry)
    headers = meta["headers"]
    stamp, url = original(meta["url"])
    captured = parsedate_to_datetime(headers["memento-datetime"]).strftime("%Y%m%d%H%M%S")
    if meta["status"] != 200 or not body or stamp != captured or row[1:3] != [stamp, url]:
        raise ValueError("Capture mismatch " + meta["url"])
    actual = digest(body)
    if actual != row[5]:
        # Old captures sometimes return a viewable GIF with a different CDX digest.
        # Keep the Memento as evidence but never count it as a digest match.
        # The 2024 frameset also has exactly the same bytes as three v0 captures.
        if url == "https://www.century.st/" and meta["sha256"] == (
            "676ef4c7919da2b2c9bba8e5c1a7d8faa41df66f905f1a2738296aff94256e17"
        ):
            meta["corroborated_by"] = "v0 / index frameset (same SHA-256)"
        elif not (url.lower().endswith(".gif") and body.startswith(b"GIF8")):
            raise ValueError("Digest mismatch " + meta["url"])
        else:
            with Image.open(BytesIO(body)) as im:
                im.verify()
    meta.update(original_url=url, capture_utc=stamp, cdx_sha1=row[5], received_sha1_base32=actual)
    return actual == row[5]


def verified_background(pair, row):
    # The Internet Archive returns this GIF without its original terminal LF.
    # Keep the observed transfer verbatim. The corrected copy is produced
    # independently by gif_copies, only on a full CDX match.
    return (
        urlsplit(row[2]).path == "/dic/bg.gif"
        and row[3] == "image/gif"
        and digest(body_for(pair) + b"\n") == row[5]
    )


def save_downloads(cache, dest, root=ROOT, *, merge=False, label="additional"):
    if label not in {"additional", "round2", "round3", "round5", "round6"}:
        raise ValueError("Unexpected preservation set")
    if dest.resolve() == (root / "archive").resolve() or any(dest.glob(label + ".*")):
        raise FileExistsError("Choose a fresh output directory")
    rows = index(root)
    raw = {}
    files = {}
    for url, pair in read_cache(cache).items():
        if pair[0]["status"] != 200:
            continue
        if (
            not validate(pair, rows[url])
            and label != "additional"
            and not (label == "round5" and verified_background(pair, rows[url]))
        ):
            raise ValueError("The indexed payload must match exactly")
        files[url] = file_for(url, pair[0], render_banners=True)
        raw[url] = pair
    with TemporaryDirectory() as temp:
        if merge:
            previous = extract(root / "supplement", label, Path(temp))
            if previous.keys() & raw.keys():
                raise ValueError("Cache must only contain new captures when merging")
            raw.update(previous)
            files.update({u: m["file"] for u, (m, _) in previous.items()})
        print("Additional responses", len(raw))
        pack(raw, dest / (label + ".warc.gz"), files)


def gif_copies(past, rows):
    """Compare legacy GIFs plus one terminal LF to the complete indexed digest."""
    copies = {}
    for address, pair in sorted(past.items()):
        meta = pair[0]
        expected = meta["cdx_sha1"]
        if not meta["original_url"].endswith(".gif") or expected == meta["received_sha1_base32"]:
            continue
        data = body_for(pair) + b"\n"
        if not data.startswith(b"GIF8") or digest(data) != expected or expected != rows[address][5]:
            continue
        with Image.open(BytesIO(data)) as im:
            im.load()
        item = copies.setdefault(
            expected,
            {
                "sources": [],
                "file": f"_history/{expected}-verified.gif",
                "sha256": hashlib.sha256(data).hexdigest(),
                "append_hex": "0a",
            },
        )
        if item["sha256"] != hashlib.sha256(data).hexdigest():
            raise ValueError("Inconsistent GIF reconstruction " + address)
        item["sources"].append(address)
    return copies


def extend(root, cache, live, past):
    """Prepare dated rendering inputs, keeping bytes reused by digest out of the WARC."""
    rows = index(root)
    new = extract(root / "supplement", "additional", cache)
    latest = extract(root / "supplement", "round2", cache)
    if latest.keys() & new.keys():
        raise ValueError("New captures overlap the first supplement")
    for meta, _ in latest.values():
        meta["batch"] = 2
    new.update(latest)
    third = {}
    if (root / "supplement/round3.json").exists():
        third = extract(root / "supplement", "round3", cache)
        if third.keys() & new.keys():
            raise ValueError("Round 3 overlaps earlier responses")
        for meta, _ in third.values():
            meta["batch"] = 3
        new.update(third)
    fifth = {}
    if (root / "supplement/round5.json").exists():
        fifth = extract(root / "supplement", "round5", cache)
        if fifth.keys() & new.keys():
            raise ValueError("Round 5 overlaps earlier responses")
        for meta, _ in fifth.values():
            meta["batch"] = 5
        new.update(fifth)
    sixth = {}
    if (root / "supplement/round6.json").exists():
        sixth = extract(root / "supplement", "round6", cache)
        if sixth.keys() & new.keys():
            raise ValueError("Round 6 overlaps earlier responses")
        for meta, _ in sixth.values():
            meta["batch"] = 6
        new.update(sixth)
    if past.keys() & new.keys():
        raise ValueError("Duplicate replay URL from v0")
    for url, pair in new.items():
        if not validate(pair, rows[url]) and (
            url in latest
            or url in third
            or url in sixth
            or url in fifth
            and not verified_background(pair, rows[url])
        ):
            raise ValueError("The indexed payload must match exactly")
        if file_for(url, pair[0], render_banners=True) != pair[0]["file"]:
            raise ValueError("Unexpected file path")
    # The expanded catalogue displays inert JPEGs for both archived Flash editions.
    for address, (meta, _) in past.items():
        if is_banner(meta["original_url"]):
            meta["file"] = file_for(address, meta, render_banners=True)
    copies = {}
    sources = defaultdict(list)
    base_digests = set()
    for group in (live, past, new):
        for address, pair in sorted(group.items()):
            meta = pair[0]
            if meta["status"] != 200 or not meta["size"]:
                continue
            d = digest(body_for(pair))
            if group is not new:
                base_digests.add(d)
            k = key(meta.get("original_url", address))
            sources[(k, d)].append((address, pair))
    old = set(past)
    past.update(new)
    available = {d for k, d in sources}
    for address, row in sorted(rows.items()):
        if address in past:
            continue
        choices = sources.get((key(row[2]), row[5]))
        if not choices:
            continue
        src, (base, path) = choices[0]
        meta = dict(
            base,
            url=address,
            original_url=row[2],
            capture_utc=row[1],
            cdx_sha1=row[5],
            received_sha1_base32=row[5],
            identical_source=src,
        )
        meta["file"] = file_for(address, meta, render_banners=True)
        copies[address] = src
        past[address] = meta, path
    matches = {
        url for url, (meta, _) in past.items() if meta["cdx_sha1"] == meta["received_sha1_base32"]
    }
    # A quotation view is a local reconstruction, never an additional network capture.
    recipes = {}
    reconstructed = verified(past, rows, cache)
    for d, (m, path) in reconstructed.items():
        if d not in available:
            past[m["url"]] = m, path
            recipes[m["url"]] = {k: m[k] for k in ("derived_from", "sha256", "cdx_sha1", "file")}
    raw_matches = available.copy()
    available.update(reconstructed)
    verified_gifs = gif_copies(past, rows)
    available.update(verified_gifs)
    dates = resolve_dates(past, rows, verified_gifs, cache)
    all_keys = {r[5] for r in rows.values()}
    original_index = json.loads((root / "archive/sources.cdx.json").read_text())[1:]
    v0_keys = {r[5] for r in original_index}
    missing = [r for r in rows.values() if r[5] not in available]
    common = load_common_archive(root, cache)
    past.update(common)
    coverage = json.loads((root / "supplement/common-crawl-coverage.json").read_text())
    supplemental = json.loads((root / "supplement/public-pages.cdx.json").read_text())[1:]
    stats = {
        "round6_responses": len(sixth),
        "round6_by_path": dict(
            Counter(urlsplit(m["original_url"]).path for m, _ in sixth.values())
        ),
        "round5_responses": len(fifth),
        "round5_by_path": dict(
            Counter(urlsplit(m["original_url"]).path for m, _ in fifth.values())
        ),
        "round5_exact": sum(m["cdx_sha1"] == m["received_sha1_base32"] for m, _ in fifth.values()),
        "round3_responses": len(third),
        "round3_by_path": dict(
            Counter(urlsplit(m["original_url"]).path for m, _ in third.values())
        ),
        "public_page_captures": len(supplemental),
        "unmatched_public_page_digests": len({r[3] for r in supplemental} - available),
        "common_crawl_collections": len(coverage["collections"]),
        "common_crawl_pending": len(coverage["pending"]),
        "common_crawl_records": len(common),
        "common_crawl_new_sha256": len(
            {m["sha256"] for m, _ in common.values()}
            - {m["sha256"] for u, (m, _) in past.items() if u not in common}
            - {m["sha256"] for m, _ in live.values()}
        ),
        "common_crawl_leading_crlf": sum(m["leading_crlf"] for m, _ in common.values()),
        "common_crawl_digests": len({m["cdx_sha1"] for m, _ in common.values()}),
        "common_crawl_only_digests": len({m["cdx_sha1"] for m, _ in common.values()} - all_keys),
        "indexed_captures": len(rows),
        "unmatched_captures": len(missing),
        "digest_verified_reconstructions": len(recipes),
        "verified_gifs": verified_gifs,
        "matched_in_warc": len(all_keys & raw_matches),
        "v0_snapshot_responses": len(old),
        "round2_responses": len(latest),
        "round2_by_path": dict(
            Counter(urlsplit(m["original_url"]).path for m, _ in latest.values())
        ),
        "new_responses": len(new),
        "new_content_sha256": len(
            {m["sha256"] for m, _ in new.values()}
            - {m["sha256"] for u, (m, _) in past.items() if u in old}
            - {m["sha256"] for m, _ in live.values()}
        ),
        "new_matching_cdx": len(matches & new.keys()),
        "new_by_type": dict(
            Counter(m["headers"]["content-type"].split(";")[0] for m, p in new.values())
        ),
        "new_matched_v0_digests": len((v0_keys & available) - base_digests),
        "unmatched_v0_digests": len(v0_keys - available),
        "indexed_digests": len(all_keys),
        "matched_digests": len(all_keys & available),
        "unmatched_digests": len(all_keys - available),
        "unmatched_by_path": dict(
            Counter(urlsplit(r[2]).path for d, r in {r[5]: r for r in missing}.items())
        ),
        "matched_same_url_extra_dates": len(copies),
        "verified_dates": len(dates),
        "verified_date_methods": dict(Counter(item["method"] for item in dates.values())),
        "historical_entries": len(past),
    }
    stats["banner_bitmaps"] = [
        {
            "source": address,
            "source_sha256": meta["sha256"],
            "file": meta["file"],
            "sha256": BANNERS[meta["sha256"]][0],
        }
        for address, (meta, _) in sorted(past.items())
        if is_banner(meta["original_url"]) and address not in copies
    ]
    outstanding = {}
    for row in missing:
        outstanding.setdefault(row[5], []).append(replay(row))
    return stats, copies, new, old, recipes, outstanding, dates


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument(
        "--merge", action="store_true", help="Include current supplement in a fresh directory"
    )
    parser.add_argument(
        "--label",
        choices=["additional", "round2", "round3", "round5", "round6"],
        default="additional",
    )
    args = parser.parse_args()
    save_downloads(args.cache, args.destination, merge=args.merge, label=args.label)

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
from urllib.parse import urlsplit

from PIL import Image

from build_history import file_for, key, original
from build_site import body_for, pack, read_cache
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
    for group in records(root / "supplement/live-assets.json").values():
        for row in group:
            address = replay(row)
            if address in rows and rows[address][5] != row[5]:
                raise ValueError(f"Conflicting CDX records for {address}")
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


def save_downloads(cache, dest, root=ROOT, *, merge=False):
    if dest.resolve() == (root / "archive").resolve() or (dest / "additional.json").exists():
        raise FileExistsError("Choose a fresh output directory")
    rows = index(root)
    raw = {}
    files = {}
    for url, pair in read_cache(cache).items():
        if pair[0]["status"] != 200:
            continue
        validate(pair, rows[url])
        files[url] = file_for(url, pair[0])
        raw[url] = pair
    with TemporaryDirectory() as temp:
        if merge:
            previous = extract(root / "supplement", "additional", Path(temp))
            if previous.keys() & raw.keys():
                raise ValueError("Cache must only contain new captures when merging")
            raw.update(previous)
            files.update({u: m["file"] for u, (m, _) in previous.items()})
        print("Additional responses", len(raw))
        pack(raw, dest / "additional.warc.gz", files)


def extend(root, cache, live, past):
    """Prepare dated rendering inputs, keeping bytes reused by digest out of the WARC."""
    rows = index(root)
    new = extract(root / "supplement", "additional", cache)
    if past.keys() & new.keys():
        raise ValueError("Duplicate replay URL from v0")
    for url, pair in new.items():
        validate(pair, rows[url])
        if file_for(url, pair[0]) != pair[0]["file"]:
            raise ValueError("Unexpected file path")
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
        meta["file"] = file_for(address, meta)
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
    all_keys = {r[5] for r in rows.values()}
    original_index = json.loads((root / "archive/sources.cdx.json").read_text())[1:]
    v0_keys = {r[5] for r in original_index}
    missing = [r for r in rows.values() if r[5] not in available]
    stats = {
        "digest_verified_reconstructions": len(recipes),
        "matched_in_warc": len(all_keys & raw_matches),
        "v0_snapshot_responses": len(old),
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
        "historical_entries": len(past),
    }
    outstanding = {}
    for row in missing:
        outstanding.setdefault(row[5], []).append(replay(row))
    return stats, copies, new, old, recipes, outstanding


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument(
        "--merge", action="store_true", help="Include current supplement in a fresh directory"
    )
    args = parser.parse_args()
    save_downloads(args.cache, args.destination, merge=args.merge)

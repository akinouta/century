"""Read original Common Crawl ARC/WARC records from a verified local range bundle."""

import base64
import gzip
import json
from collections import Counter
from datetime import datetime
from hashlib import sha1, sha256
from io import BytesIO
from urllib.parse import urlsplit

from warcio.archiveiterator import ArchiveIterator

from build_history import file_for
from collect import alias


def record_url(row):
    first = int(row["offset"])
    last = first + int(row["length"]) - 1
    return f"https://data.commoncrawl.org/{row['filename']}#bytes={first}-{last}"


def parse_capture(row, raw):
    """Require the byte range, HTTP status, archived URI, date and CDX digest."""
    if len(raw) != int(row["length"]) or row["status"] != "200":
        raise ValueError("Incorrect Common Crawl range")
    if urlsplit(row["url"]).hostname not in ("century.st", "www.century.st"):
        raise ValueError("Unexpected site")
    records = ArchiveIterator(BytesIO(raw))
    record = next(records)
    if record.rec_type != "response" or record.http_headers.get_statuscode() != "200":
        raise ValueError("Missing archived HTTP response")
    hdr = record.rec_headers
    if record.format == "arc":
        url = hdr["uri"]
        stamp = hdr["archive-date"]
    else:
        url = hdr["WARC-Target-URI"]
        stamp = datetime.fromisoformat(hdr["WARC-Date"]).strftime("%Y%m%d%H%M%S")
    body = record.content_stream().read()
    digest = base64.b32encode(sha1(body).digest()).decode()
    # Some 2018 WARC records include one HTTP separator in the stored
    # payload. Require the *entire* block and the indexed payload to agree
    # before excluding it. Preserve the original compressed range unmodified.
    leading_crlf = False
    if digest != row["digest"] and body.startswith(b"\r\n") and record.format == "warc":
        block = gzip.decompress(raw).partition(b"\r\n\r\n")[2][: int(hdr["Content-Length"])]
        if (
            "sha1:" + base64.b32encode(sha1(block).digest()).decode() != hdr["WARC-Block-Digest"]
            or hdr["WARC-Payload-Digest"] != "sha1:" + row["digest"]
        ):
            raise ValueError("Invalid WARC block")
        leading_crlf = True
        body = body[2:]
        digest = base64.b32encode(sha1(body).digest()).decode()
    if (
        url != row["url"]
        or stamp != row["timestamp"]
        or digest != row["digest"]
        or next(records, None) is not None
    ):
        raise ValueError("Unverified Common Crawl capture " + record_url(row))
    mime = record.http_headers.get_header("Content-Type") or row["mime"]
    if mime.split(";")[0].strip().lower() not in (
        "text/html",
        "image/gif",
        "image/jpeg",
        "image/png",
        "application/pdf",
    ):
        raise ValueError("Unsupported public format")
    mime = mime.split(";")[0].strip().lower() + mime[len(mime.split(";")[0]) :]
    meta = dict(
        url=record_url(row),
        original_url=url,
        capture_utc=stamp,
        cdx_sha1=digest,
        received_sha1_base32=digest,
        status=200,
        size=len(body),
        sha256=sha256(body).hexdigest(),
        headers={"content-type": mime},
        common_crawl=row["collection"],
        leading_crlf=leading_crlf,
        batch=3,
    )
    meta["file"] = file_for(meta["url"], meta)
    return meta, body


def check_catalogue(root, records):
    """Reconcile every selected public CDX row, including any outstanding ranges."""
    index = json.loads((root / "supplement/common-crawl-coverage.json").read_text())
    groups = index["collections"]
    retrieved = Counter(r["collection"] for r in records)
    missing = Counter(r["collection"] for r in index["pending"])
    if (retrieved.keys() | missing.keys()) - groups.keys():
        raise ValueError("Unknown collection")
    if len({record_url(r) for r in records + index["pending"]}) != len(records) + len(
        index["pending"]
    ):
        raise ValueError("Duplicate Common Crawl range")
    for key, row in groups.items():
        if retrieved[key] != row["verified"] or retrieved[key] + missing[key] != row["selected"]:
            raise ValueError("Inconsistent collection size " + key)
    return index


def load_common_archive(root, cache):
    records = json.loads((root / "supplement/common-crawl.json").read_text())
    check_catalogue(root, records)
    captures = {}
    with (root / "supplement/common-crawl.records.gz").open("rb") as bundle:
        for row in records:
            if row["bundle_offset"] != bundle.tell():
                raise ValueError("Unexpected record offset")
            raw = bundle.read(int(row["length"]))
            if sha256(raw).hexdigest() != row["record_sha256"]:
                raise ValueError("Common Crawl record was modified")
            meta, body = parse_capture(row, raw)
            if row.get("payload_skip", 0) != (2 if meta["leading_crlf"] else 0):
                raise ValueError("Inconsistent HTTP separator information")
            url = meta["url"]
            if url in captures or meta["sha256"] != row["body_sha256"]:
                raise ValueError("Invalid Common Crawl entry")
            path = cache / alias(url)
            path.write_bytes(body)
            captures[url] = meta, path
        if bundle.read(1):
            raise ValueError("Unexpected trailing Common Crawl record")
    return captures

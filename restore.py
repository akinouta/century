"""Verify the indexed WARC response bodies and regenerate the derivatives offline."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from warcio.archiveiterator import ArchiveIterator

from build_history import build
from build_site import mirror
from collect import alias


def extract(archive, label, cache):
    rows = json.loads((archive / (label + ".json")).read_text(encoding="utf-8"))
    entries = {}
    with (archive / (label + ".warc.gz")).open("rb") as stream:
        iterator = ArchiveIterator(stream)
        for record, meta in zip(iterator, rows, strict=True):
            data = record.raw_stream.read()
            url = meta["url"]
            if (
                url != record.rec_headers["WARC-Target-URI"]
                or int(record.http_headers.get_statuscode()) != meta["status"]
                or len(data) != meta["size"]
                or sha256(data).hexdigest() != meta["sha256"]
                or iterator.get_record_offset() != meta["offset"]
            ):
                raise ValueError(f"Archive verification failed for {url}")
            path = cache / alias(url)
            path.write_bytes(data)
            entries[url] = meta, path
    print(f"{label}: {len(entries)} verified responses")
    return entries


def restore(archive, output):
    if any((output / name).exists() for name in ("site", "archive", "replay.py")):
        raise FileExistsError("Choose a new output directory")
    with TemporaryDirectory() as temp:
        cache = Path(temp)
        current = extract(archive, "century", cache)
        past = extract(archive, "history", cache)
        (output / "archive").mkdir(parents=True)
        (output / "archive/century.json").write_bytes((archive / "century.json").read_bytes())
        (output / "archive/sources.cdx.json").write_bytes(
            (archive / "sources.cdx.json").read_bytes()
        )
        mirror(current, output / "site")
        build(past, output)
        (output / "replay.py").write_bytes(Path(__file__).with_name("replay.py").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path, default=Path("archive"))
    args = parser.parse_args()
    restore(args.archive, args.output)

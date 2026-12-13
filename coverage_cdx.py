"""Match CDX payload digests to locally preserved bytes, regardless of capture date."""

import argparse
import json
from base64 import b32encode
from collections import Counter, defaultdict
from hashlib import sha1
from pathlib import Path
from tempfile import TemporaryDirectory

from restore import extract


def coverage(archive):
    by_digest = defaultdict(list)
    with TemporaryDirectory() as temp:
        for section in ("century", "history"):
            for url, (meta, raw) in extract(archive, section, Path(temp)).items():
                fingerprint = b32encode(sha1(raw.read_bytes()).digest()).decode()
                if meta["status"] == 200 and meta["size"]:
                    by_digest[fingerprint].append(url)
    rows = json.loads((archive / "sources.cdx.json").read_text(encoding="utf-8"))[1:]
    counts = Counter(row[5] for row in rows)
    found = counts.keys() & by_digest.keys()
    return {
        "indexed_captures": len(rows),
        "indexed_digests": len(counts),
        "digests_matching_stored_bytes": len(found),
        "captures_matching_stored_bytes": sum(counts[k] for k in found),
        "matching_responses_by_digest": {k: sorted(by_digest[k]) for k in sorted(found)},
        "unmatched_digests": sorted(counts.keys() - found),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?", default=Path("archive"))
    folder = parser.parse_args().archive
    report = coverage(folder)
    print({k: v for k, v in report.items() if isinstance(v, int)})
    (folder / "coverage.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

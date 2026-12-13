"""Package and read back the offline edition and complete preservation set."""

import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parent
README = "使用说明.txt"


def files(directory):
    return sorted(p for p in directory.rglob("*") if p.is_file())


def package(dest, entries):
    with ZipFile(dest, "w", compression=ZIP_DEFLATED, compresslevel=8) as out:
        for name, source in sorted(entries.items()):
            compression = ZIP_STORED if source.suffix == ".gz" else ZIP_DEFLATED
            out.write(source, name, compress_type=compression)
    with ZipFile(dest) as result:
        if len(result.namelist()) != len(entries) or result.testzip() is not None:
            raise ValueError(f"Damaged archive: {dest}")
        for name, source in entries.items():
            if result.read(name) != source.read_bytes():
                raise ValueError(f"Changed bytes in {name}")
    print(dest.name, len(entries), dest.stat().st_size)
    return sha256(dest.read_bytes()).hexdigest() + "  " + dest.name + "\n"


def release(output):
    output.mkdir(parents=True, exist_ok=True)
    site = ROOT / "site"
    portable = {"Century/" + p.relative_to(site).as_posix(): p for p in files(site)}
    portable.update({"Century/" + name: ROOT / name for name in ("replay.py", README)})
    inputs = files(site) + files(ROOT / "archive") + files(ROOT / "evidence")
    inputs.extend(ROOT.glob("*.py"))
    inputs.extend(
        ROOT / name
        for name in (
            "README.md",
            README,
            "requirements.txt",
            "catalogue.html",
            ".gitignore",
            ".gitattributes",
        )
    )
    complete = {"Century-preservation/" + p.relative_to(ROOT).as_posix(): p for p in inputs}
    manifest = package(output / "Century-offline.zip", portable)
    manifest += package(output / "Century-preservation.zip", complete)
    (output / "SHA256SUMS.txt").write_text(manifest, encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    release(parser.parse_args().output)

"""Export the reconstructed site and its supplemental reproducibility tools."""

import argparse
from pathlib import Path

from rebuild_web import ROOT, check_sources
from release import files, package


def export(site, directory):
    check_sources(ROOT, expanded=True)
    directory.mkdir(parents=True, exist_ok=True)
    name = "Century-wayback-5.zip"
    if (directory / name).exists():
        raise FileExistsError(directory / name)
    entries = {"Century/" + p.relative_to(site).as_posix(): p for p in files(site / "public")}
    for leaf in (
        "README.md",
        "original.sha256",
        "routes.json",
        "serve.py",
        "sources.json",
        "identical-sources.json",
        "quotation-sources.json",
        "recovery.json",
        "unmatched.json",
        "verified-dates.json",
        "forum-evidence.json",
        "forum-menus.json",
        "dictionary.json",
    ):
        entries["Century/" + leaf] = site / leaf
    for leaf in (
        "rebuild_web.py",
        "archived_banner.py",
        "archival_matches.py",
        "common_archive.py",
        "build_history.py",
        "history.py",
        "web_server.py",
        "test_web.py",
        "original.sha256",
        "WEBSITE.md",
        "WEBSITE-v0.md",
        "package_web.py",
        "wayback.py",
        "quotes.py",
        "resume_wayback.py",
        "forum.py",
        "forum_listings.py",
        "forum_evidence.py",
        "forum_topics.py",
        "dictionary_archive.py",
        "supplement.sha256",
        "RECOVERY.md",
    ):
        entries["Century/rebuild-tools/" + leaf] = ROOT / leaf
    for file in files(ROOT / "supplement"):
        entries["Century/rebuild-tools/" + file.relative_to(ROOT).as_posix()] = file
    checksum = package(directory / name, entries)
    (directory / "Century-wayback-5.sha256").write_text(checksum, encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--site", type=Path, default=ROOT / "website")
    args = parser.parse_args()
    export(args.site, args.directory)

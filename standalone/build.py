"""Run python -m standalone.build [output.html] from the repository root."""

import argparse
import base64
import gzip
import html
import json
import mimetypes
import posixpath
import re
from functools import partial
from pathlib import Path
from urllib.parse import unquote, urlsplit

from build_site import ATTR
from collect import charset

HERE = Path(__file__).resolve().parent
root = HERE.parent / "website/public"


def rewrite_link(m, path, paths):
    val = html.unescape(next(g for g in m.groups()[3:] if g is not None))
    if not val or val.startswith(("#", "//")) or urlsplit(val).scheme:
        return m[0]
    target = urlsplit(val)
    k = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(target.path)))
    if k not in paths:
        return m[0]
    key = html.escape(k, quote=True)
    fragment = html.escape(target.fragment, quote=True)
    if m[2].lower() == "href" and paths[k].suffix in (".htm", ".html"):
        return ' href="#' + key + '" data-century="' + key + '" data-fragment="' + fragment + '"'
    if m[2].lower() == "src" and paths[k].suffix in (".htm", ".html"):
        return ' data-frame="' + key + '"'
    if paths[k].suffix in (".htm", ".html"):
        return m[0]
    return m[1] + m[2] + m[3] + '"@@ASSET(' + key + ')@@"'


def build(out):
    pages = {}
    assets = {}
    paths = {
        p.relative_to(root).as_posix(): p
        for p in root.rglob("*")
        if p.is_file() and "_status" not in p.parts and p.suffix != ".bin"
    }
    for path, p in paths.items():
        if p.suffix in (".html", ".htm"):
            raw = p.read_bytes()
            doc = raw.decode(charset(raw), "replace")
            doc = re.sub(r"(?i)charset=[\w-]+", "charset=UTF-8", doc)
            doc = doc.replace(
                "img-src 'self' file: data:", "img-src 'self' file: data: blob:"
            ).replace("frame-src 'self' file:", "frame-src 'self' file: about:")
            pages[path] = ATTR.sub(partial(rewrite_link, path=path, paths=paths), doc)
        else:
            assets[path] = [
                mimetypes.guess_type(path)[0] or "application/octet-stream",
                base64.b64encode(p.read_bytes()).decode("ascii"),
            ]
    assert "index.html" in pages
    packed = base64.b64encode(
        gzip.compress(
            json.dumps([pages, assets], ensure_ascii=False, separators=(",", ":")).encode(),
            compresslevel=6,
            mtime=0,
        )
    ).decode()
    viewer = (HERE / "viewer.html").read_text(encoding="utf-8")
    out.write_text(viewer.replace("@@DATA@@", packed), encoding="utf-8")
    print(len(pages), len(assets), out.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=HERE / "Century.html")
    build(parser.parse_args().output)

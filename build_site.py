"""Build a portable, file:// friendly mirror from verified responses. Never fetch."""

import argparse
import json
import posixpath
import re
from collections import Counter
from hashlib import sha256
from html import unescape
from http import HTTPStatus
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from warcio.archiveiterator import ArchiveIterator
from warcio.statusandheaders import StatusAndHeaders
from warcio.warcwriter import WARCWriter

from collect import BANNER, HOME, XREA, alias, charset, normalize

# Match only the original attribute spans. Serializing the HTML tree would repair
# legacy markup and can change how browsers render the frames and nested tables.
ATTR = re.compile(
    r"""(?is)(\s)(href|src|background|action|codebase|data)(\s*=\s*)(?:"([^"]*)"|'([^']*)'|([^\s>]+))"""
)
META = re.compile(r"(?is)<meta\b[^>]*?charset\s*=")
HEAD = re.compile(r"(?is)<head(?:\s+[^>]*)?>")
XREA_JS = "_assets/xrea_header.js"
XREA_PNG = "_assets/bnr_xrea.png"


def read_cache(*folders):
    entries = {}
    for folder in folders:
        for path in sorted(folder.glob("*.json")):
            meta = json.loads(path.read_text())
            url = meta["url"]
            if path.stem != alias(url):
                raise ValueError("URL mismatch " + url)
            entries[url] = meta, path.with_suffix("")
    return entries


def body_for(pair):
    meta, path = pair
    body = path.read_bytes()
    if len(body) != meta["size"] or sha256(body).hexdigest() != meta["sha256"]:
        raise ValueError("Body mismatch " + meta["url"])
    return body


def filename(meta):
    url = meta["url"]
    if url == XREA:
        return XREA_JS
    if url == BANNER:
        return XREA_PNG
    if not url.startswith(HOME):
        return "_assets/" + Path(urlsplit(url).path).name
    path = urlsplit(url).path[1:]
    if meta["status"] != 200 or urlsplit(url).query:
        return "_status/" + alias(url)[:16] + ".html"
    if not path or path.endswith("/"):
        path += "index.html"
    if path.endswith(".shtml"):
        path = path[:-6] + ".html"
    if any(x in ("", "..", ".") for x in path.split("/")) or re.search(r'[\\:*?"<>|]', path):
        raise ValueError("Invalid filename " + path)
    return path


def write(path, content):
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.exists() or path.read_bytes() != content:
        path.write_bytes(content)


def rel(source, target):
    return posixpath.relpath(target, posixpath.dirname(source) or ".")


def convert(body, url, name, resolve, historical=False):
    # latin1 gives a lossless byte-to-character mapping, even with malformed Shift_JIS.
    if not body:
        return body
    text = body.decode("latin1")

    def local(m):
        attr = m[2].lower()
        value = next(x for x in m.groups()[3:] if x is not None)
        if not value.strip() or value.strip().startswith(("#", "mailto:", "tel:", "data:")):
            return m[0]
        raw = re.sub(r"&(?:#\d+|#x[\da-fA-F]+|[a-zA-Z]+);", lambda m: unescape(m[0]), value).strip()
        dest = urljoin(url, raw)
        if attr == "action":
            return m[1] + m[2] + m[3] + '"about:blank"'
        if historical and attr == "href" and raw.lower().startswith(("javascript:", "file:")):
            return m[1] + m[2] + m[3] + '"#"'
        if dest.split("#")[0] == XREA or raw == "//cache1.value-domain.com/xrea_header.js":
            target = XREA_JS
        else:
            target = resolve(dest, attr)
        if target:
            mapped = rel(name, target)
            if "#" in value:
                mapped += "#" + value.partition("#")[2]
        elif (
            historical
            and attr == "href"
            and urlsplit(dest).hostname in ("century.st", "www.century.st")
        ):
            mapped = "#"  # No live CGI calls from historical message boards.
        elif attr == "href" and not raw.lower().startswith(("file:", "javascript:")):
            # Keep citations and external navigation. A missing internal page
            # must not turn into a different local file with a similar name.
            if dest == raw or not dest.startswith(("https:", "http:")):
                return m[0]
            mapped = dest.replace("&", "&amp;")
        else:
            mapped = (
                "about:blank"
                if (
                    attr in ("action", "href")
                    or re.search(r"(?is)<iframe[^>]*$", text[max(0, m.start() - 400) : m.start()])
                )
                else "data:,"
            )
        return m[1] + m[2] + m[3] + '"' + mapped.replace('"', "&quot;") + '"'

    if historical:
        # Some board scripts build tags from user input. Preserve them in the WARC,
        # keeping the presentation copy static and free of script-generated links.
        text = re.sub(r"(?is)<script\b[^>]*>.*?</script\s*>", "", text)
    # Keep the legacy plug-in's layout box but disable executable controls.
    text = re.sub(r'(?is)(<object\b[^>]*?)\sclassid="clsid:[^"]+"', r"\1", text)
    text = re.sub(
        r'(?is)(<param\b[^>]*?name=["\']?movie["\']?\s+value=)"[^"]+"', r'\1"data:,"', text
    )
    text = ATTR.sub(local, text)
    if "MM_jumpMenu" in text:
        text = re.sub(
            r'(?i)(<option\b[^>]*?\s)value=(".*?")',
            lambda opt: opt[1] + "value=" + ATTR.sub(local, " href=" + opt[2]).split("=", 1)[1],
            text,
        )
    extra = ""
    if re.search(r"<form\b", text, re.IGNORECASE) and not historical:
        extra += """<meta http-equiv="Content-Security-Policy" content="form-action 'none'">"""
    if not META.search(text[:2048]):
        enc = {"cp932": "Shift_JIS", "utf-8": "utf-8", "euc_jp": "EUC-JP"}[charset(body)]
        extra += '<meta charset="' + enc + '">'
    if historical:
        # Read-only presentation of archived, user-authored boards.
        extra += """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file: data:; style-src 'unsafe-inline' 'self' file:; frame-src 'self' file:; form-action 'none'; base-uri 'none'">"""
        text = re.sub(r'(?is)<meta\b[^>]*?http-equiv\s*=\s*["\']?refresh[^>]*>', "", text)
        text = re.sub(r"(?i)<(input|button|textarea|select)\b", r"<\1 disabled", text)
        text = re.sub(r"(?i)<base\b[^>]*>", "", text)
    if extra:
        header = HEAD.search(text)
        if header:
            text = text[: header.end()] + extra + text[header.end() :]
        else:
            start = re.match(r"(?is)\s*(?:<!doctype[^>]*>)?", text).end()
            text = text[:start] + extra + text[start:]
    return text.encode("latin1")


def mirror(entries, dest):
    names = {url: filename(m) for url, (m, _) in entries.items()}
    external = Counter()
    internal = Counter()
    written = {}

    def resolve(dest_url, attr):
        if dest_url.startswith("file:"):
            external[dest_url] += 1
            return None
        key = normalize(HOME, dest_url)
        if key:
            if key not in names:
                internal[key] += 1
            return names.get(key)
        key = dest_url.split("#")[0].replace("http://", "https://", 1)
        if key in names:
            return names[key]
        if attr != "href":
            external[dest_url] += 1
        return None

    for url, name in sorted(names.items()):
        meta, path = entries[url]
        body = body_for((meta, path))
        if url == XREA:
            # The ad occupies space in the original layout, including in the menu frame.
            if BANNER.encode() not in body:
                raise ValueError("The hosting banner script changed. Review the asset URLs.")
            body = (
                b'var centuryBanner = new URL("bnr_xrea.png",document.currentScript.src).href;\n'
                + body.replace(BANNER.encode(), b"' + centuryBanner + '")
            )
        elif "text/html" in meta["headers"].get("content-type", "") and meta["status"] == 200:
            body = convert(body, url, name, resolve)
        elif url.endswith(".css"):
            raise ValueError("Review CSS for embedded links before publishing.")
        previous = written.get(name.casefold())
        if previous and ((dest / name).read_bytes() != body or name != names[previous]):
            raise ValueError(f"Filename collision {name} {url} {previous}")
        write(dest / name, body)
        written[name.casefold()] = url
    return names, {"outside": external, "uncollected": internal}


def pack(entries, path, names):
    records = []
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("wb") as f:
        writer = WARCWriter(f, gzip=True)
        for url, pair in sorted(entries.items()):
            meta = pair[0]
            body = body_for(pair)
            status = meta["status"]
            http = StatusAndHeaders(
                f"{status} {HTTPStatus(status).phrase}",
                list(meta["headers"].items()),
                protocol="HTTP/1.1",
            )
            offset = f.tell()
            entry = writer.create_warc_record(
                url,
                "response",
                payload=BytesIO(body),
                length=len(body),
                http_headers=http,
                warc_headers_dict={"WARC-Date": meta["time"].replace("+00:00", "Z")},
            )
            with entry.raw_stream:
                writer.write_record(entry)
            records.append({**meta, "file": names.get(url), "offset": offset})
    with path.open("rb") as f:
        count = 0
        for i, entry in enumerate(ArchiveIterator(f)):
            u = entry.rec_headers["WARC-Target-URI"]
            if (
                u != records[i]["url"]
                or sha256(entry.raw_stream.read()).hexdigest() != records[i]["sha256"]
            ):
                raise ValueError("WARC mismatch " + u)
            count += 1
        if count != len(entries):
            raise ValueError("WARC record count mismatch")
    write(
        path.with_suffix("").with_suffix(".json"),
        json.dumps(records, ensure_ascii=False, indent=2).encode(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, default=Path("."))
    parser.add_argument("--pack", action="store_true")
    args = parser.parse_args()
    entries = read_cache(*args.cache)
    names, issues = mirror(entries, args.out / "site")
    print(
        "HTTP", Counter(m["status"] for m, _ in entries.values()), "Files", len(set(names.values()))
    )
    print("Uncollected", len(issues["uncollected"]), "Outside", len(issues["outside"]))
    write(
        args.out / "archive" / "gaps.json",
        json.dumps(issues, ensure_ascii=False, indent=2).encode(),
    )
    if args.pack:
        pack(entries, args.out / "archive" / "century.warc.gz", names)

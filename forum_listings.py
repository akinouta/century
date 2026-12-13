"""Read public BBS directory rows whose corresponding message body is missing."""

import re
from collections import defaultdict
from html import unescape
from urllib.parse import parse_qs, urlsplit

from build_site import body_for, write
from collect import charset

AI_ROW = re.compile(
    r'<a href="\./index.cgi\?mode=res&namber=(\d+)&[^"]+"><img [^>]*>\s*'
    r"<b>(.*?)</b></a><br><small>└#\1　\[作成:([^\]]+)\](?:　\[[^\]]*\])?</small></td>"
    r"<th>(\d+)</th><td>([^<]*)"
)
QA_ROW = re.compile(
    r'<a href="\./cf.cgi\?mode=all&namber=(\d+)&[^"]+"><img [^>]*alt="TOPIC">\s*'
    r"([^<]*)</a></td>\s*<th>(\d+)件</th><td>(.*?)</td><td>.*?</td>"
    r"<td><small>([^<]+)</small></td>"
)
MOBILE_ROW = re.compile(
    r'<a href="\./ib(?:bsk|kt)\.cgi\?mode=al2&nam=(\d+)(&[^"]+)">No\1<br>'
    r"([^<]*)</a><br>([^<]*)<br>\((\d\d/\d\d \d\d:\d\d)\)"
)


def text(raw):
    # Display names only, without contact links or board-specific user IDs.
    return unescape(re.sub(r"<[^>]+>", "", raw)).strip()


def listings(entry):
    meta = entry[0]
    url = urlsplit(meta["original_url"])
    mode = parse_qs(url.query).get("mode", [""])[0]
    if mode not in ("", "al2") or url.path not in (
        "/bbs/index.cgi",
        "/bbs/",
        "/bbs2/cf.cgi",
        "/bbs/ibbsk.cgi",
        "/bbs/ibkt.cgi",
    ):
        return
    raw = body_for(entry)
    page = raw.decode(charset(raw), "replace")
    if url.path in ("/bbs/", "/bbs/index.cgi"):
        board = "early" if parse_qs(url.query).get("no") == ["1"] else "ai"
        for n, title, when, count, name in AI_ROW.findall(page):
            # The board clipped some titles at a byte limit, even halfway through
            # a Shift_JIS character. Keep the ellipsis and only complete characters.
            title = re.sub(r"\ufffd(?=\.\.$)", "", title)
            yield board, int(n), int(n), text(title), text(name), when, int(count), "created"
    elif url.path == "/bbs2/cf.cgi":
        for n, title, count, name, when in QA_ROW.findall(page):
            yield "qa", int(n), int(n), text(title), text(name), when, int(count), "updated"
    else:
        for n, args, title, name, when in MOBILE_ROW.findall(page):
            query = parse_qs(args)
            thread = query.get("t", [n])[0]
            if not thread.isdecimal():
                continue
            count = None
            if thread == n and (suffix := re.search(r"-(\d+)$", name)):
                count = int(suffix[1])
                name = name[: suffix.start()]
            yield "ai", int(n), int(thread), text(title), text(name), when, count, "mobile"


def build_listings(past, posts, public):
    present = {(p[0], p[1]) for p in posts}
    selected = {}
    for _, entry in sorted(past.items()):
        meta = entry[0]
        if "identical_source" in meta or "derived_from" in meta:
            continue
        for board, n, thread, title, name, when, count, kind in listings(entry):
            if not title or (board, n) in present:
                continue
            record = dict(
                board=board,
                number=n,
                thread=thread,
                title=title,
                author=name,
                time=when,
                reply_count=count,
                kind=kind,
                source=meta["file"],
                stamp=meta["capture_utc"],
            )
            rank = (kind != "mobile", not title.endswith(".."), meta["capture_utc"])
            if (board, n) not in selected or rank > selected[board, n][0]:
                selected[board, n] = rank, record
    result = sorted(
        (r for rank, r in selected.values()), key=lambda r: (r["stamp"], r["number"]), reverse=True
    )
    sources = defaultdict(list)
    for r in result:
        sources[r["source"]].append(r)
    # Link to the exact listing inside a converted snapshot, never to a blank reply form.
    for source, entries in sources.items():
        path = public / source
        raw = path.read_bytes()
        for r in entries:
            n = str(r["number"]).encode()
            if r["kind"] == "mobile":
                marker = b"No" + n + b"<br>"
            elif r["board"] in ("ai", "early"):
                marker = "└#".encode("cp932") + n + "　".encode("cp932")
            else:
                titles = re.findall(rb'<img [^>]*alt="TOPIC">\s*([^<]*)</a>', raw)
                found = [v for v in titles if text(v.decode(charset(raw), "replace")) == r["title"]]
                if len(found) != 1:
                    raise ValueError(f"Ambiguous question listing in {source}")
                marker = found[0] + b"</a>"
            if raw.count(marker) != 1:
                raise ValueError(f"Unrecognized listing {n} in {source}")
            raw = raw.replace(marker, b'<span id="listing-' + n + b'"></span>' + marker, 1)
        write(path, raw)
    return result

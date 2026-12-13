"""Recover compact topic headings and distinguish references from first-hand posts."""

import json
import re
import unicodedata
from collections import Counter, defaultdict
from html import unescape
from urllib.parse import parse_qs, urljoin, urlsplit

from build_site import body_for, write
from collect import charset
from forum_listings import text
from web_server import request_key

# The original board uses both script URLs and local fragments for its topic
# ribbon. Some of those fragments point *past* the last post on the page.
HEADER = re.compile(
    rb'<a href="([^"]+)"><img [^>]*alt="(?:New|Nomal|UpDate)">\s*'
    rb"([^<\r\n]+?)\(([0-9]+)\)</a>"
)
DESTINATION = re.compile(rb"(?:#(\d+)|\./index\.cgi\?namber=(\d+)&mode=res&no=([01]))")
MOBILE = re.compile(
    r'<a href="(\./ibbsk\.cgi\?mode=al2&nam=(\d+)&[^"]*)">'
    r"(&lt;前の親|次の親&gt;|最初のﾚｽ|次のﾚｽ&gt;)</a>"
)
MOVED = re.compile(
    r"■(\d+)\s+(.*?)\s*\n□投稿者/ (.+?)\(\d+回\)-"
    r"\((\d{4}/\d{2}/\d{2})\(\w+\) (\d\d:\d\d:\d\d)\) \[ID:[^\]]+\]"
    r"\s+親記事\s+引用\s+(.+)",
    re.S,
)


def reviewed_mentions(posts):
    """Only explicit references. Never infer numbers from gaps or dates."""
    for p in posts:
        if p[0] != "ai" or p[13]:
            continue
        title, body = p[4], p[6]
        cleaned = unicodedata.normalize("NFKC", body)
        if (
            "削除のお知らせ" in title
            and "削除" in cleaned
            and ("管理人" in p[5] or p[5] == "削除人")
        ):
            # Only the number(s) attached to the deletion statement. Never
            # interpret unrelated numerals or the moderator's signature.
            match = re.search(
                r"(?:記事番号|発言番号|No[. ]?|^)(\d{3,5}(?:(?:,|と|および)\d{3,5})*)(?:の(?:書き込み|投稿|記事)|は削除|を(?:注意事項|削除))",
                cleaned,
                re.I,
            )
            if match:
                for n in re.findall(r"\d+", match[1]):
                    yield int(n), "deleted", p, {}
        elif title == "スレッド移動" and "管理人" in p[5] and (match := MOVED.fullmatch(body)):
            n, topic, author, day, clock, quoted = match.groups()
            yield (
                int(n),
                "moved",
                p,
                dict(
                    title=topic.strip(),
                    author=author,
                    date=day.replace("/", "-") + " " + clock,
                    excerpt=quoted,
                ),
            )
        else:
            pair = re.search(r"上の(\d+) (\d+)のような変な書き込み", cleaned)
            if pair:
                for n in pair.groups():
                    yield int(n), "mention", p, {}
            for match in re.finditer(r"(?i)No[. ]?(\d{3,5})\s*(?:のレス|はミスです)", cleaned):
                yield int(match[1]), "mention", p, {}


def compact_ad(row):
    return row["board"] == "ai" and row["stamp"].startswith("2017") and row["title"] == "無邪&#2"


def evidence_link(row, scope):
    return f"forum.html#board={row['board']}&scope={scope}&q=%23{row['number']}"


def relative_link(row, scope):
    return b"../" + evidence_link(row, scope).replace("&", "&amp;").encode("ascii")


def connect_quotes(past, posts, directory, hints, public, stats):
    """Keep blank response forms and offer an independently attested post or menu."""
    listed = {(r["board"], r["number"]): r for r in directory if not r.get("suspected")}
    known = {(p[0], p[1]) for p in posts} | {(r["board"], r["number"]) for r in directory}
    present = {(p[0], p[1]): p[2] for p in posts if not p[13]}
    subjects = {(b, t) for (b, _), t in present.items() if t}
    linked = blank = restored = 0
    for meta, path in past.values():
        url = urlsplit(meta["original_url"])
        if url.path != "/bbs/index.cgi":
            continue
        args = parse_qs(url.query)
        if args.get("mode") != ["res"] or not args.get("namber", [""])[0].isdigit():
            continue
        board = "early" if args.get("no") == ["1"] else "ai"
        topic = int(args["namber"][0])
        number = int(args.get("IN", ["0"])[0])
        raw = body_for((meta, path))
        empty = not re.search("■".encode("cp932") + rb"\d+</td>", raw)
        if not (number or empty):
            continue
        ident = board, topic
        prefix = f"../forum.html#board={board}&amp;"
        links = []
        mark = ""
        if ident in subjects:
            links.append(f'<a target="_top" href="{prefix}topic={topic}">保存分を読む #{topic}</a>')
        elif ident in listed:
            links.append(
                f'<a target="_top" href="{prefix}scope=listing&amp;q=%23{topic}">目録 #{topic}</a>'
            )
        if number and present.get((board, number)) == topic:
            links.append(f'<a target="_top" href="{prefix}q=%23{number}">引用対象 #{number}</a>')
            restored += int(empty)
        elif number and empty and board == "ai" and ident in listed and ("ai", number) not in known:
            # The CDX address identifies the requested number, but a blank form
            # cannot establish its title, author, date or contents.
            anchor = f"ref-{number}"
            mark = f' id="{anchor}"'
            hints.setdefault(
                number,
                dict(
                    board=board,
                    number=number,
                    thread=topic,
                    kind="query",
                    anchor=anchor,
                    source=meta["file"],
                    stamp=meta["capture_utc"],
                    href=url.geturl(),
                    label=listed[ident]["title"],
                ),
            )
            links.append(
                f'<a target="_top" href="{prefix}scope=refs&amp;q=%23{number}">参照番号 #{number}</a>'
            )
        if not links:
            continue
        notice = "この保存ページには投稿本文がありません。　" if empty else ""
        note = (
            f'<div{mark} style="text-align:center;font-size:small">［復元版］{notice}'
            + "　".join(links)
            + "</div>"
        )
        file = public / meta["file"]
        content = file.read_bytes()
        body = re.search(rb"(?i)<body\b[^>]*>", content)
        if not body:
            raise ValueError("Missing reply page body in " + meta["file"])
        write(file, content[: body.end()] + note.encode(charset(raw)) + content[body.end() :])
        linked += 1
        blank += int(empty)
    stats.update(
        reply_pages_linked=linked, blank_reply_pages_linked=blank, blank_quote_targets=restored
    )


def index_evidence(past, posts, directory, site, stats, revisions):
    public = site / "public"
    present = {(p[0], p[1]) for p in posts} | {(r["board"], r["number"]) for r in directory}
    headings = defaultdict(list)
    mobile = {}
    annotations = defaultdict(dict)
    routes = json.loads((site / "routes.json").read_text())
    for _address, (meta, path) in sorted(past.items()):
        if "identical_source" in meta or "derived_from" in meta:
            continue
        u = urlsplit(meta["original_url"])
        q = parse_qs(u.query)
        src = meta["file"]
        stamp = meta["capture_utc"]
        if u.path in ("/bbs/", "/bbs/index.cgi") and not q.get("mode"):
            board = "early" if q.get("no") == ["1"] else "ai"
            raw = body_for((meta, path))
            for position, item in enumerate(HEADER.finditer(raw)):
                link = DESTINATION.fullmatch(item[1])
                if not link:
                    continue
                n = int(link[1] or link[2])
                if link[3] and link[3] != (b"1" if board == "early" else b"0"):
                    continue
                if (board, n) in present:
                    continue
                title = text(item[2].decode(charset(raw), "replace"))
                if not title or "\ufffd" in title:
                    raise ValueError("Incomplete compact title")
                record = dict(
                    number=n,
                    board=board,
                    title=title,
                    reply_count=int(item[3]),
                    stamp=stamp,
                    source=src,
                    href=item[1].decode("ascii"),
                )
                headings[board, n].append(record)
                annotations[src][position] = record
        elif (
            u.path == "/bbs/ibbsk.cgi" and q.get("mode") == ["al2"] and q.get("no", ["0"]) == ["0"]
        ):
            raw = body_for((meta, path))
            for href, number, label in MOBILE.findall(raw.decode(charset(raw), "replace")):
                args = parse_qs(urlsplit(href).query)
                n = int(number)
                if ("ai", n) in present or args.get("no") != ["0"]:
                    continue
                topic = int(args.get("t", [0])[0])
                r = dict(
                    board="ai",
                    number=n,
                    kind="mobile",
                    label=unescape(label),
                    thread=topic,
                    href=href,
                    source=src,
                    stamp=stamp,
                )
                if n not in mobile or stamp > mobile[n][0]["stamp"]:
                    mobile[n] = r, label

    # Re-read the converted anchor by its position and verify caption and
    # count. A single page can have dozens of *identical* displayed labels.
    for source, positions in annotations.items():
        file = public / source
        data = file.read_bytes()
        links = list(HEADER.finditer(data))
        for i, row in sorted(positions.items(), reverse=True):
            match = links[i]
            if (
                text(match[2].decode(charset(data), "replace")) != row["title"]
                or int(match[3]) != row["reply_count"]
            ):
                raise ValueError("Compact topic link moved in " + source)
            # Only replace dead anchors in the reading copy. Keep working
            # links to archived pages, even if only the reply form survives.
            if match[1] in (b"#", f"#{row['number']}".encode()):
                scope = "listingAds" if compact_ad(row) else "compact"
                data = data[: match.start(1)] + relative_link(row, scope) + data[match.end(1) :]
            start = match.start()
            data = (
                data[:start] + f'<span id="listing-{row["number"]}"></span>'.encode() + data[start:]
            )
        write(file, data)

    compact = []
    for (_board, n), rows in sorted(headings.items()):
        rows.sort(key=lambda r: (r["stamp"], r["source"]), reverse=True)
        latest = rows[0]
        flagged = compact_ad(latest)
        versions = {}
        for row in rows:
            versions.setdefault((row["title"], row["reply_count"]), row)
            if row["href"].startswith("./"):
                key = request_key(urljoin("/bbs/", row["href"]))
                scope = "listingAds" if flagged else "compact"
                routes["captures"].setdefault(key, "/" + evidence_link(row, scope))
        compact.append(
            dict(
                latest,
                kind="compact",
                thread=n,
                author="",
                time="",
                suspected=flagged,
                versions=list(versions.values())[1:],
            )
        )
    directory.extend(compact)
    directory.sort(key=lambda r: (r["stamp"], r["number"]), reverse=True)
    present.update(headings)
    hints = {}
    for n, (r, label) in mobile.items():
        if ("ai", n) in present:
            continue
        file = public / r["source"]
        raw = file.read_bytes()
        needle = (">" + label + "</a>").encode(charset(raw))
        if raw.count(needle) != 1:
            raise ValueError("Ambiguous mobile link")
        r["anchor"] = "ref-" + str(n)
        mark = b'><span id="' + r["anchor"].encode() + b'"></span>'
        dead = b'<a href="#"' + needle
        if dead in raw:
            write(
                file,
                raw.replace(
                    dead, b'<a href="' + relative_link(r, "refs") + b'"' + mark + needle[1:]
                ),
            )
        else:
            write(file, raw.replace(needle, mark + needle[1:]))
        hints[n] = r
    for n, kind, p, detail in reviewed_mentions(posts):
        if ("ai", n) in present:
            continue
        hints[n] = dict(
            board="ai",
            number=n,
            kind=kind,
            source=p[7],
            stamp=p[8],
            anchor=f"post-{p[1]}",
            via=p[1],
            via_title=p[4],
            **detail,
        )

    connect_quotes(past, posts, directory, hints, public, stats)
    stats["compact_topics"] = len(compact)
    stats["compact_appearances"] = sum(len(rows) for rows in headings.values())
    stats["compact_suspected_ads"] = sum(r["suspected"] for r in compact)
    stats["directory_visible"] = len(directory) - stats["compact_suspected_ads"]
    stats["references_only"] = len(hints)
    stats["references_by_kind"] = dict(Counter(r["kind"] for r in hints.values()))
    report = dict(
        revisions=revisions,
        topics=[r for key in sorted(headings) for r in headings[key]],
        references=sorted(hints.values(), key=lambda r: (r["kind"] != "moved", r["number"])),
    )
    for file, data in (("routes.json", routes), ("forum-evidence.json", report)):
        write(
            site / file,
            (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode(),
        )
    return report["references"]

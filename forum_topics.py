"""Connect historical board menus to surviving posts and preserve dated title changes."""

import json
import re
from collections import Counter, defaultdict
from urllib.parse import parse_qs, urljoin, urlsplit

from build_site import body_for, write
from collect import charset
from forum_evidence import DESTINATION, HEADER, evidence_link
from forum_listings import AI_ROW, MOBILE_ROW, QA_ROW, listings, text
from web_server import request_key

# Converted pages keep the original titles and numbers but may have different hrefs.
# A few already carry a listing anchor added by forum_listings.
AI_LINK = re.compile(
    rb'<a href="([^"]+)"><img [^>]*>\s*<b>(.*?)</b></a><br><small>'
    rb'(?:<span id="listing-\d+"></span>)?\x84\xa4#(\d+)\x81\x40\['
)
MOBILE_LINK = re.compile(rb'<a href="([^"]+)">(?:<span id="listing-\d+"></span>)?No(\d+)<br>')
QA_LINK = re.compile(
    rb'<a href="([^"]+)"><img [^>]*alt="TOPIC">\s*([^<]*|<span id="listing-\d+"></span>[^<]*)</a>'
)


def board_urls(meta):
    u = urlsplit(meta["original_url"])
    args = parse_qs(u.query)
    mode = args.get("mode", [""])[0]
    if u.path in ("/bbs/", "/bbs/index.cgi") and not mode:
        return "early" if args.get("no") == ["1"] else "ai", AI_ROW, AI_LINK
    if u.path == "/bbs2/cf.cgi" and not mode:
        return "qa", QA_ROW, QA_LINK
    if u.path in ("/bbs/ibkt.cgi", "/bbs/ibbsk.cgi") and mode in ("", "al2"):
        return "ai", MOBILE_ROW, MOBILE_LINK


def menu_entries(entry):
    """Yield the original row and its ordinal among one kind of link on this page."""
    meta = entry[0]
    board_info = board_urls(meta)
    if not board_info or "identical_source" in meta or "derived_from" in meta:
        return
    board, pattern, link = board_info
    raw = body_for(entry)
    codec = charset(raw)
    if link is AI_LINK:
        for i, m in enumerate(HEADER.finditer(raw)):
            dest = DESTINATION.fullmatch(m[1])
            if not dest or dest[3] and int(dest[3]) != (board == "early"):
                continue
            yield (
                HEADER,
                i,
                dict(
                    board=board,
                    number=int(dest[1] or dest[2]),
                    title=text(m[2].decode(codec, "replace")),
                    reply_count=int(m[3]),
                    href=m[1].decode("ascii"),
                    kind="compact",
                ),
            )
    page = raw.decode(codec, "replace")
    for i, (m, row) in enumerate(zip(pattern.finditer(page), listings(entry), strict=True)):
        b, n, thread, title, _, _, count, kind = row
        # Two mobile labels were clipped midway through a Shift_JIS character.
        title = re.sub(r"\ufffd(?=\.\.$)", "", title)
        if "\ufffd" in title:
            raise ValueError("Unrecognized menu text in " + meta["file"])
        if b != board or int(m[1]) != n:
            raise ValueError("Mismatched board entry " + meta["file"])
        yield (
            link,
            i,
            dict(
                board=board,
                number=n,
                title=title,
                reply_count=count,
                href=m[0].split('"')[1],
                kind=kind,
                thread=thread,
            ),
        )


def check_position(link, m, codec, row):
    if link is HEADER:
        return (
            int(m[3]) == row["reply_count"] and text(m[2].decode(codec, "replace")) == row["title"]
        )
    if link is AI_LINK:
        return int(m[3]) == row["number"]
    if link is MOBILE_LINK:
        return int(m[2]) == row["number"]
    return text(m[2].decode(codec, "replace")) == row["title"]


def wire_menu(path, changes, mark):
    data = path.read_bytes()
    codec = charset(data)
    disabled = 'aria-disabled="true" title="閲覧専用・リンク先未収録"'.encode(codec)
    if not mark:
        # The landing copies disable unresolved links instead of using a hash.
        data = data.replace(disabled, b'href="#"')
    replacements = []
    anchors = set()
    for link, entries in changes.items():
        matches = list(link.finditer(data))
        for i, row, target in entries:
            if i >= len(matches) or not check_position(link, matches[i], codec, row):
                raise ValueError(f"Unexpected topic on {path} at {row['number']}")
            match = matches[i]
            if mark:
                anchor = row["anchor"]
                if anchor in anchors:
                    raise ValueError("Repeated entry in " + path.name)
                anchors.add(anchor)
                replacements.append(
                    (match.start(), match.start(), f'<span id="{anchor}"></span>'.encode())
                )
            if match[1] == b"#":
                href = "../" + target.lstrip("/").replace("&", "&amp;")
                replacements.append((match.start(1), match.end(1), href.encode("ascii")))
    if replacements:
        for start, end, payload in sorted(replacements, reverse=True):
            data = data[:start] + payload + data[end:]
        if not mark:
            data = data.replace(b'href="#"', disabled)
        write(path, data)
    return len(replacements) - len(anchors)


def variations(rows):
    """Keep a source for each different title or reply count, newest first."""
    unique = {}
    for row in sorted(rows, key=lambda r: (r["stamp"], r["source"]), reverse=True):
        unique.setdefault((row["title"], row["reply_count"]), row)
    return [
        dict(
            title=r["title"],
            reply_count=r["reply_count"],
            stamp=r["stamp"],
            source=r["source"],
            anchor=r["anchor"],
        )
        for r in unique.values()
    ]


# Match only the board's own navigation labels, keeping the original byte
# sequence around them. Never enable reply, edit, delete or login controls.
READ_LINK = re.compile(
    rb'<a href="([^"]+)">(?:<span id="ref-\d+"></span>)?('
    + b"|".join(
        re.escape(label.encode("cp932"))
        for label in (
            "＜一覧表示に戻る",
            "トピック表示",
            "全スレッドリスト表示",
            "記事検索",
            "過去ログ",
            "HELP",
            "発言ランク",
            "最初のﾚｽ",
            "次のﾚｽ&gt;",
            "&lt;前のﾚｽ",
            "ﾚｽ新着順",
            "&lt;前の親",
            "次の親&gt;",
        )
    )
    + b"|"
    + re.escape("前ﾚｽ".encode("cp932"))
    + rb"\d+|\d+-\d+)</a>"
)


def restore_reading_links(public, past, messages, listed, hints, copies, stats):
    """Offer the saved thread or list only where the original link has no replay."""
    tools = defaultdict(list)
    pages = []
    for entry in past.values():
        m = entry[0]
        u = urlsplit(m["original_url"])
        if u.path not in ("/bbs/", "/bbs/index.cgi", "/bbs/ibbsk.cgi"):
            continue
        q = parse_qs(u.query)
        board = "early" if q.get("no") == ["1"] else "ai"
        mode = q.get("mode", [""])[0]
        if mode in ("man", "ran") and u.path == "/bbs/index.cgi" and not q.get("KLOG"):
            tools[board, mode].append((int(m["capture_utc"]), m["file"]))
        if mode in ("", "res", "al2"):
            pages.append((entry, board))

    def destination(label, href, board, stamp):
        # The old mobile template misplaced two separators. Only offer the
        # named thread when the root message itself can be verified.
        if (label.startswith("前ﾚｽ") or label == "ﾚｽ新着順") and href.startswith("./ibbsk.cgi"):
            match = re.search(r"mode=al2&?nam=(\d+)&", href)
            if match and board == "ai":
                n = int(match[1])
                p = messages.get((board, n))
                if p and p[2] == n:
                    return "mobile_thread", f"forum.html#board=ai&topic={n}"
            return
        if not href.startswith(("./index.cgi?", "./isrch.cgi?", "./ibbsk.cgi?")):
            return
        q = parse_qs(urlsplit(href).query)
        b = "early" if q.get("no") == ["1"] else "ai"
        if b != board:
            return
        mode = q.get("mode", [""])[0]
        reader = f"forum.html#board={board}"
        if label == "＜一覧表示に戻る" and not mode:
            return "list", "bbs/sakidori.html" if board == "early" else "bbs/index.html"
        if label in ("トピック表示", "全スレッドリスト表示") and not mode:
            return "topics", reader + "&scope=topics"
        if label == "記事検索" and not mode:
            return "search", reader
        if label == "過去ログ" and mode == "log":
            return (
                "logs",
                "archive.html#view=past&category=aibbs&q=KLOG" if board == "ai" else reader,
            )
        if (label, mode) in (("HELP", "man"), ("発言ランク", "ran")) and tools[board, mode]:
            return mode, min(tools[board, mode], key=lambda row: (abs(row[0] - stamp), row[0]))[1]
        if mode == "al2" and q.get("nam", [""])[0].isdigit():
            n = int(q["nam"][0])
            if (board, n) in messages:
                return "mobile_post", reader + f"&q=%23{n}"
            if (board, n) in listed:
                return "mobile_list", evidence_link(listed[board, n], "listing")
            if board == "ai" and n in hints:
                return "mobile_ref", evidence_link(hints[n], "refs")
        if mode == "res" and q.get("RES") == [label] and q.get("namber", [""])[0].isdigit():
            n = int(q["namber"][0])
            p = messages.get((board, n))
            if p and p[2] == n:
                return "thread", reader + f"&topic={n}"

    counts = Counter()
    for entry, board in pages:
        m = entry[0]
        file = public / m["file"]
        data = file.read_bytes()
        if b'<a href="#">' not in data:
            continue
        current = list(READ_LINK.finditer(data))
        if not any(r[1] == b"#" for r in current):
            continue
        original = list(READ_LINK.finditer(body_for(entry)))
        # An earlier restoration may already have marked up mobile links.
        # Match by label occurrence only if the counts and order still agree.
        if [r[2] for r in current] != [r[2] for r in original]:
            continue
        changes = []
        for before, after in zip(original, current, strict=True):
            if after[1] != b"#" or not before[1].isascii():
                continue
            target = destination(
                before[2].decode("cp932"), before[1].decode("ascii"), board, int(m["capture_utc"])
            )
            if not target:
                continue
            kind, dest = target
            href = "../" + dest.replace("&", "&amp;")
            caption = (
                "復元版・保存分を表示"
                if kind not in ("thread", "mobile_thread")
                else "復元版・このスレッドの保存分をまとめて表示"
            )
            anchor = f'<a target="_top" href="{href}" title="{caption}">'.encode("cp932")
            changes.append((after.start(), after.end(), anchor + after[2] + b"</a>"))
            counts[kind] += 1
        if changes:
            for start, end, replacement in reversed(changes):
                data = data[:start] + replacement + data[end:]
            write(file, data)
        if copies.get(m["file"]) == "bbs/index.html":
            # Apply the same verified range links to the relocated landing page.
            landing = public / copies[m["file"]]
            disabled = 'aria-disabled="true" title="閲覧専用・リンク先未収録"'.encode("cp932")
            saved = landing.read_bytes()
            parts = iter(re.finditer(rb"<a [^>]*>(\d+-\d+)</a>", saved))
            edits = []
            for old in original:
                if not re.fullmatch(rb"\d+-\d+", old[2]):
                    continue
                item = next(parts, None)
                if not item or item[1] != old[2]:
                    raise ValueError("Landing page thread ranges changed")
                if disabled not in item[0]:
                    continue
                alt = destination(old[2].decode(), old[1].decode(), board, int(m["capture_utc"]))
                if alt and alt[0] == "thread":
                    title = "復元版・このスレッドの保存分をまとめて表示"
                    href = "../" + alt[1].replace("&", "&amp;")
                    attr = f'target="_top" href="{href}" title="{title}"'.encode("cp932")
                    edits.append((item.start(), item.end(), item[0].replace(disabled, attr)))
            for start, end, replacement in reversed(edits):
                saved = saved[:start] + replacement + saved[end:]
            counts["landing_ranges"] += len(edits)
            write(landing, saved)
    stats.update(forum_navigation_links=sum(counts.values()), forum_navigation_by_kind=dict(counts))


def restore_topics(site, past, posts, directory, hints, stats):
    public = site / "public"
    messages = {(p[0], p[1]): p for p in posts if not p[13]}
    listed = {(r["board"], r["number"]): r for r in directory if r["kind"] != "compact"}
    compact = {(r["board"], r["number"]): r for r in directory if r["kind"] == "compact"}
    sources = json.loads((site / "sources.json").read_text())["recovered"]
    copies = {
        sources[name]["local_snapshot"]: name
        for name in ("bbs/index.html", "bbs2/index.html", "bbs/sakidori.html")
        if name in sources
    }
    routes_path = site / "routes.json"
    routes = json.loads(routes_path.read_text())
    captures = routes["captures"]
    old_count = len(captures)
    linked = 0
    records = defaultdict(list)
    for _addr, entry in sorted(past.items()):
        meta = entry[0]
        changes = defaultdict(list)
        for link, i, row in menu_entries(entry):
            ident = row["board"], row["number"]
            if ident in compact and meta["file"] in copies:
                target = "/" + evidence_link(
                    row, "listingAds" if compact[ident]["suspected"] else "compact"
                )
                remember = False
            elif ident in listed:
                target = "/" + evidence_link(row, "listing")
                remember = True
            elif ident in messages:
                p = messages[ident]
                target = f"/forum.html#board={p[0]}&"
                remember = p[1] == p[2] and row["reply_count"] is not None
                target += f"topic={p[1]}" if p[1] == p[2] else f"q=%23{p[1]}"
            else:
                continue
            # wire_early_board handles its own aliases, including short bookmarks.
            if row["board"] != "early" and row["href"].startswith("./"):
                key = request_key(urljoin(meta["original_url"], row["href"]))
                captures.setdefault(key, target)
            row.update(
                source=meta["file"], stamp=meta["capture_utc"], anchor=f"entry-{row['number']}"
            )
            changes[link].append((i, row, target))
            if remember:
                records[ident].append(row)
        if changes:
            file = meta["file"]
            linked += wire_menu(public / file, changes, True)
            if file in copies:
                linked += wire_menu(public / copies[file], changes, False)
    for hint in hints:
        if hint["kind"] == "mobile":
            key = request_key(urljoin("/bbs/", hint["href"]))
            captures.setdefault(key, "/" + evidence_link(hint, "refs"))
    restore_reading_links(
        public, past, messages, listed, {h["number"]: h for h in hints}, copies, stats
    )
    titles = {}
    extended = 0
    revised = 0
    for ident, rows in sorted(records.items()):
        timeline = variations(rows)
        if ident in messages:
            titles[f"{ident[0]}/{ident[1]}"] = timeline
            continue
        item = listed[ident]
        extras = [
            r
            for r in timeline
            if (r["title"], r["reply_count"]) != (item["title"], item["reply_count"])
        ]
        if not extras:
            continue
        revised += 1
        item["versions"] = extras
        # A clipped title may be missing a half character before the ellipsis.
        # Only expand it when one complete, unambiguous title is attested.
        if item["title"].endswith(".."):
            longer = {
                r["title"]
                for r in extras
                if r["title"].startswith(item["title"][:-2])
                and not r["title"].endswith("..")
                and "\ufffd" not in r["title"]
            }
            if len(longer) == 1:
                item["full_title"] = longer.pop()
                extended += 1
    stats.update(
        full_directory_titles=extended,
        additional_directory_versions=revised,
        topic_menu_links=linked,
        topic_menu_routes=len(captures) - old_count,
        topic_menu_rows=sum(map(len, records.values())),
        topics_with_menus=len(titles),
        topics_with_changes=sum(len(v) > 1 for v in titles.values()),
    )
    evidence = [r for k in sorted(records) for r in records[k]]
    for path, data in ((site / "forum-menus.json", evidence), (routes_path, routes)):
        write(
            path, (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()
        )
    return titles

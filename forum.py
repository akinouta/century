"""Index only messages present in the public, read-only forum captures."""

import json
import re
from collections import Counter, defaultdict
from html import unescape
from urllib.parse import parse_qs, urlsplit

from build_site import body_for
from collect import charset
from forum_evidence import index_evidence
from forum_listings import build_listings
from forum_topics import restore_topics
from web_server import request_key

AI = re.compile(r"■(\d+)</td>")
QA = re.compile(r"<font color=#FB8D64>\[(\d+)\]</font>")
WHEN = re.compile(r"\((\d{4}/\d{2}/\d{2})\(\w+\) (\d\d:\d\d:\d\d)\)")


def clean(s):
    # Strip tags before decoding entities so literal text such as &lt;B&gt; is preserved.
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]*>", "", s)
    return unescape(s).strip()


def field(pattern, block):
    match = re.search(pattern, block, re.S)
    return clean(match[1]) if match else ""


def desktop(text, board, mode):
    # Delimit posts by the number in their display header, never a quote form or edit link.
    parts = (AI if board in ("ai", "early") else QA).split(text)
    parent = None
    if board == "qa" and mode == "all":
        # Some reversed listings link quotes to the last reply number rather than the root.
        parent = next(
            (
                n
                for n, block in zip(parts[1::2], parts[2::2], strict=True)
                if "親トピック/" in block.split("投稿者/")[0]
            ),
            None,
        )
    for n, block in zip(parts[1::2], parts[2::2], strict=True):
        when = WHEN.search(block)
        if not when:
            continue
        date = when[1].replace("/", "-") + " " + when[2]
        if board in ("ai", "early"):
            title = field(r"<b>　(.*?)</b>", block)
            name = field(r"投稿者/\s*(.*?)\s*<small>", block)
            thread = field(r"namber=(\d+)&mode=res[^>]*?&IN=", block)
            body = field(r"<!--c-->(.*?)</td>", block)
        else:
            title = field(r"<font color=#7275EF>(.*?)</font>", block)
            name = field(r"投稿者/ (.*?) -<small>", block)
            thread = parent or field(r"&namber=(\d+)", block)
            # In 'alk' the byline itself is inside an enclosing list.
            body = field(r"<ul><br>(.*?)</ul></ul>", block.partition("</small>")[2])
        if body:
            yield board, n, thread, date, title, name, body


def mobile(text, query):
    # Mobile dates omit the year. Never infer it from the crawl timestamp.
    match = re.search(
        r"戻</a>\]-(\d+)/(親|ﾚｽ)<hr>(.*?)<hr>(.*?)<br>\[ID:[^\]]*\]<br><br>"
        r"(.*?)<br><br>(\d\d/\d\d \d\d:\d\d)<br>(?:<a [^>]+>HP</a>)?\[",
        text,
        re.S,
    )
    if not match:
        return
    n, kind, title, author, body, date = match.groups()
    if n != query.get("nam", [""])[0]:
        raise ValueError("Mobile post ID mismatch")
    thread = n if kind == "親" else query.get("t", [""])[0]
    body = body.split("--><a href=", 1)[0]
    if clean(body):
        yield "ai", n, thread, date, clean(title), clean(author), clean(body)


def read_posts(entry):
    meta = entry[0]
    u = urlsplit(meta["original_url"])
    mode = parse_qs(u.query).get("mode", [""])[0]
    if u.path == "/bbs/ibbsk.cgi" and mode == "al2":
        raw = body_for(entry)
        yield from mobile(raw.decode(charset(raw), "replace"), parse_qs(u.query))
        return
    if u.path in ("/bbs/", "/bbs/index.cgi"):
        board = "early" if parse_qs(u.query).get("no") == ["1"] else "ai"
    elif u.path == "/bbs2/cf.cgi" and mode in ("alk", "all", "n_w"):
        board = "qa"
    else:
        return
    raw = body_for(entry)
    yield from desktop(raw.decode(charset(raw), "replace"), board, mode)


def suspected_ad(post):
    board, number, _, date, title, author, body = post[:7]
    # Keep normal concert reports and links intact. These off-topic
    # promotions on the spoiler board were identified in the original text.
    if board == "early":
        return number in (445, 1064, 1314, 1323)
    return (
        board == "ai"
        and date.startswith(("2017-", "2018-"))
        and bool(
            re.search(
                r"https?://|www[.]|ブランド|コピー|偽物|販売",
                title + " " + author + " " + body,
                re.I,
            )
        )
    )


def collect_posts(past, old):
    chosen = {}
    versions = {}
    previous = set()
    first_seen = {}
    by_file = defaultdict(list)
    sources = {}
    for url, entry in sorted(past.items()):
        meta = entry[0]
        if "identical_source" in meta or "derived_from" in meta:
            continue
        seen = set()
        for board, n, thread, date, title, author, body in read_posts(entry):
            ident = board, n
            if url in old:
                previous.add(ident)
            first_seen[ident] = min(first_seen.get(ident, 6), meta.get("batch", 1))
            if ident not in seen:
                by_file[meta["file"]].append((board, n, date))
                sources[meta["file"]] = meta
                seen.add(ident)
            # Keep one search result per board/number. All versions remain in their snapshots.
            rank = (len(date) == 19, bool(thread), meta["capture_utc"], len(body))
            post = [
                board,
                int(n),
                int(thread or 0),
                date,
                title,
                author,
                body,
                meta["file"],
                meta["capture_utc"],
            ]
            # Mobile snippets omit the year and can be truncated. Compare
            # desktop versions only, retaining a dated source for each text.
            if len(date) == 19:
                group = versions.setdefault(ident, {})
                if body not in group or meta["capture_utc"] < group[body][8]:
                    group[body] = post
            if ident not in chosen or rank > chosen[ident][0]:
                chosen[ident] = rank, post
    appearances = index_appearances(by_file, sources)
    data = []
    for ident, (_, post) in chosen.items():
        data.append(
            [
                *post,
                ident not in previous,
                len(appearances["posts"]["/".join(ident)]),
                first_seen[ident] == 2,
                first_seen[ident] == 3,
                suspected_ad(post),
                first_seen[ident] == 5,
                first_seen[ident] == 6,
            ]
        )
    data.sort(key=lambda p: (len(p[3]) == 19, p[3], p[0], p[1]), reverse=True)
    revisions = {}
    for ident, group in versions.items():
        if len(group) < 2:
            continue
        current = chosen[ident][1]
        prior = [
            dict(stamp=p[8], source=p[7], body=p[6]) for p in group.values() if p[6] != current[6]
        ]
        revisions[current[0] + "/" + str(current[1])] = sorted(prior, key=lambda r: r["stamp"])
    return data, revisions, appearances, by_file


def index_appearances(by_file, sources):
    """Link each post to every downloaded page on which its body actually appears."""
    pages = []
    refs = defaultdict(list)
    for filename in sorted(sources, key=lambda f: (sources[f]["capture_utc"], f), reverse=True):
        meta = sources[filename]
        url = urlsplit(meta["original_url"])
        params = parse_qs(url.query)
        if url.path == "/bbs/ibbsk.cgi":
            kind = "mobile"
        elif url.path == "/bbs2/cf.cgi":
            kind = "qa"
        elif params.get("mode") == ["res"]:
            kind = "quote" if "IN" in params else "thread"
        else:
            kind = "board"
        page_id = len(pages)
        pages.append([filename, meta["capture_utc"], kind, "common_crawl" in meta])
        for board, n, _ in by_file[filename]:
            refs[board + "/" + n].append(page_id)
    return {"pages": pages, "posts": refs}


def wire_early_board(public, past, posts, listings):
    """Preserve the original topic links and offer the joined, read-only thread."""
    landing = public / "bbs/sakidori.html"
    if not landing.is_file():
        return
    counts = Counter(p[2] for p in posts if p[0] == "early" and not p[13])
    listed = {r["number"] for r in listings if r["board"] == "early"}
    # Keep real capture routes first. Short bookmarks can omit the page
    # and display style. A directory-only topic must open the original
    # listing record, never an unrelated page or a blank response form.
    routes_file = public.parent / "routes.json"
    routes = json.loads(routes_file.read_text())
    destinations = routes["captures"]
    readers = {}
    for n in counts.keys() | listed:
        anchor = f"topic={n}" if n in counts else f"scope=listing&q=%23{n}"
        dest = "/forum.html#board=early&" + anchor
        readers[n] = dest
        for suffix in ("", "&page=0", "&page="):
            key = request_key(f"/bbs/index.cgi?mode=res&namber={n}&no=1" + suffix)
            destinations.setdefault(key, dest)
    pages = [landing]
    for entry in past.values():
        meta = entry[0]
        u = urlsplit(meta["original_url"])
        q = parse_qs(u.query)
        if u.path == "/bbs/index.cgi" and q.get("no") == ["1"] and not q.get("mode"):
            pages.append(public / meta["file"])
            for query in re.findall(
                rb'href="\./index.cgi\?(mode=res&namber=[0-9&=A-Za-z_-]+)"', body_for(entry)
            ):
                params = parse_qs(query.decode("ascii"))
                if params.get("no") != ["1"] or not params.keys() <= {
                    "mode",
                    "namber",
                    "page",
                    "RES",
                    "H",
                    "no",
                }:
                    continue
                number = params["namber"][0]
                if number.isdecimal() and int(number) in readers:
                    key = request_key("/bbs/index.cgi?" + query.decode("ascii"))
                    destinations.setdefault(key, readers[int(number)])
    routes_file.write_text(json.dumps(routes, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    for page in pages:
        raw = page.read_bytes()
        codec = charset(raw)

        def link(m, codec=codec):
            n = int(m[1])
            if n in counts:
                anchor = f"topic={n}"
                label = f"保存分を読む（{counts[n]}件）"
            elif n in listed:
                anchor = f"scope=listing&amp;q=%23{n}"
                label = "目録のみ"
            else:
                return m[0]
            item = f'<a target="_top" href="../forum.html#board=early&amp;{anchor}">{label}</a>　'
            return item.encode(codec) + m[0]

        raw = re.sub("└#".encode(codec) + rb"(\d+)" + "　".encode(codec), link, raw)
        for caption, href in (
            ("記事検索", "../forum.html#board=early"),
            ("過去ログ", "../archive.html#view=past&amp;category=先取りBBS"),
        ):
            url = href.replace("先取りBBS", "%E5%85%88%E5%8F%96%E3%82%8ABBS")
            disabled = (
                '<a aria-disabled="true" title="閲覧専用・リンク先未収録">' + caption + "</a>"
            )
            target = '<a href="' + url + '" target="_top" title="復元版">' + caption + "</a>"
            raw = raw.replace(disabled.encode(codec), target.encode(codec))
        page.write_bytes(raw)
    (public / "bbs/missing.html").write_bytes(landing.read_bytes())


def publish(root, site, past, old, new, copies, stats):
    from build_site import write

    public = site / "public"
    posts, revisions, appearances, by_file = collect_posts(past, old)
    stats["post_source_pages"] = len(by_file)
    stats["post_occurrences"] = sum(map(len, by_file.values()))
    stats["posts_on_multiple_pages"] = sum(p[10] > 1 for p in posts)
    stats["posts_on_multiple_dates"] = sum(
        len({appearances["pages"][i][1][:8] for i in refs}) > 1
        for refs in appearances["posts"].values()
    )
    stats["posts_with_revisions"] = len(revisions)
    listings = build_listings(past, posts, public)
    hints = index_evidence(past, posts, listings, site, stats, revisions)
    menus = restore_topics(site, past, posts, listings, hints, stats)
    wire_early_board(public, past, posts, listings)
    stats["directory_only"] = len(listings)
    stats["directory_topics"] = sum(r["thread"] == r["number"] for r in listings)
    stats["round2_new_posts"] = sum(p[11] for p in posts)
    stats["round5_new_posts"] = sum(p[14] for p in posts)
    stats["round5_discussion_posts"] = sum(p[14] and not p[13] for p in posts)
    stats["round6_new_posts"] = sum(p[15] for p in posts)
    stats["round6_discussion_posts"] = sum(p[15] and not p[13] for p in posts)
    stats["round3_new_posts"] = sum(p[12] for p in posts)
    stats["suspected_ads"] = sum(p[13] for p in posts)
    stats["visible_posts"] = sum(not p[13] for p in posts)
    stats["visible_by_board"] = dict(Counter(p[0] for p in posts if not p[13]))
    stats["visible_new_posts"] = sum(p[9] and not p[13] for p in posts)
    stats["round3_discussion_posts"] = sum(p[12] and not p[13] for p in posts)
    stats["posts_by_board"] = dict(Counter(p[0] for p in posts))
    stats["additional_posts_by_board"] = dict(Counter(p[0] for p in posts if p[9]))
    stats["posts_total"] = len(posts)
    stats["new_posts"] = sum(p[9] for p in posts)
    stats["threads_with_posts"] = len({(p[0], p[2]) for p in posts if p[2]})
    dated = [p[3] for p in posts if len(p[3]) == 19]
    stats["posted_dates"] = [min(dated), max(dated)]
    stats["mobile_only"] = len(posts) - len(dated)
    for filename, items in by_file.items():
        page = public / filename
        raw = page.read_bytes()
        for board, number, date in items:
            n = str(number).encode()
            if len(date) != 19:
                at = b"]-" + n + b"/"
            elif board in ("ai", "early"):
                at = "■".encode("cp932") + n + b"</td>"
            else:
                at = b"[" + n + b"]</font>"
            if at not in raw:
                raise ValueError(f"Missing post {number} in {filename}")
            raw = raw.replace(at, b'<span id="post-' + n + b'"></span>' + at, 1)
        write(page, raw)
    topics = {p[1] for p in posts if p[0] == "ai" and p[1] == p[2]}
    for board, folder in (("ai", "bbs"), ("qa", "bbs2")):
        page = public / folder / "index.html"
        raw = page.read_bytes()
        label = "ほかの記録</a>"
        target = (
            label + '　<a target="_top" href="../forum.html#board=' + board + '">投稿全文検索</a>'
        )
        if label.encode(charset(raw)) not in raw:
            raise ValueError(f"Missing forum navigation on {page}")
        codec = charset(raw)
        raw = raw.replace(label.encode(codec), target.encode(codec), 1)
        if board == "ai":
            for caption, href in (
                ("記事検索", "../forum.html#board=ai"),
                ("発言ランク", "../archive.html#view=past&amp;q=mode%3Dran"),
                ("過去ログ", "../archive.html#view=past&amp;category=aibbs"),
            ):
                disabled = (
                    '<a aria-disabled="true" title="閲覧専用・リンク先未収録">' + caption + "</a>"
                )
                working = '<a target="_top" href="' + href + '" title="復元版">' + caption + "</a>"
                raw = raw.replace(disabled.encode(codec), working.encode(codec))

            def reader_link(match, codec=codec):
                if int(match[1]) not in topics:
                    return match[0]
                link = (
                    '<br><small><a target="_top" href="../forum.html#board=ai&amp;topic='
                    + match[1].decode()
                    + '">保存分を読む</a></small>'
                )
                return match[0].removesuffix(b"</td>") + link.encode(codec) + b"</td>"

            raw = re.sub("■".encode(codec) + rb"(\d+)</td>", reader_link, raw)
        write(page, raw)
    icon = next(
        (
            entry
            for entry in new.values()
            if urlsplit(entry[0]["original_url"]).path == "/bbs2/uph.gif"
        ),
        None,
    )
    if icon:
        write(public / "bbs2/uph.gif", body_for(icon))

    def js(variable, rows):
        return (
            "window."
            + variable
            + "="
            + json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
            + ";\n"
        ).encode()

    write(public / "_assets/posts.js", js("centuryPosts", posts))
    write(public / "_assets/appearances.js", js("centuryAppearances", appearances))
    write(public / "_assets/listings.js", js("centuryListings", listings))
    write(public / "_assets/references.js", js("centuryReferences", hints))
    write(public / "_assets/menus.js", js("centuryMenus", menus))
    write(public / "_assets/revisions.js", js("centuryRevisions", revisions))
    asset = public / "_assets/catalogue.js"
    catalogue = json.loads(asset.read_text().split("=", 1)[1].strip().removesuffix(";"))
    # Keep the replay GIFs at their old URLs and link separately to the copies
    # with the exact byte sequence in the archive index.
    gif_links = {}
    for item in stats["verified_gifs"].values():
        source = past[item["sources"][0]]
        write(public / item["file"], body_for(source) + bytes.fromhex(item["append_hex"]))
        for address in item["sources"]:
            gif_links[past[address][0]["file"]] = item["file"]
    encoded = {
        (meta["cdx_sha1"], meta["decoded_sha256"])
        for meta, _ in past.values()
        if "decoded_sha256" in meta
    }
    provenance = {}
    for address, (m, _path) in past.items():
        kind = "same" if address in copies else "new" if address in new else "v0"
        if m.get("batch") == 2 and address in new:
            kind = "new-round2"
        if m.get("batch") == 3 and address in new:
            kind = "new-round3"
        if m.get("batch") == 5 and address in new:
            kind = "new-round5"
        if m.get("batch") == 6 and address in new:
            kind = "new-round6"
        if "common_crawl" in m:
            kind = "new-common"
        if "derived_from" in m:
            kind = "verified"
        if m["cdx_sha1"] != m["received_sha1_base32"]:
            if m["file"] in gif_links:
                kind += "-gif"
            elif (m["cdx_sha1"], m["sha256"]) in encoded:
                kind += "-decoded"
            else:
                kind += "-diff"
        if "verified_date" in m:
            kind = "date-" + m["verified_date"]
        provenance[m["file"]] = kind
    for row in catalogue:
        if row[1]:
            row.append(provenance[row[2]])
            if row[2] in gif_links:
                row.append(gif_links[row[2]])
    write(asset, js("centuryRecords", catalogue))
    for name in ("forum.html", "catalogue.html"):
        write(
            public / ("archive.html" if name == "catalogue.html" else name),
            (root / "supplement" / name).read_bytes(),
        )
    print("Forum posts", stats["posts_total"], "including", stats["new_posts"], "new")

"""Index only messages present in the public, read-only forum captures."""

import re
from collections import Counter
from html import unescape
from urllib.parse import parse_qs, urlsplit

from build_site import body_for
from collect import charset
from forum_listings import build_listings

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
    parts = (AI if board == "ai" else QA).split(text)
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
        if board == "ai":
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
        board = "ai"
    elif u.path == "/bbs2/cf.cgi" and mode in ("alk", "all"):
        board = "qa"
    else:
        return
    raw = body_for(entry)
    yield from desktop(raw.decode(charset(raw), "replace"), board, mode)


def collect_posts(past, old):
    chosen = {}
    previous = set()
    prior_round = set()
    counts = Counter()
    for url, entry in sorted(past.items()):
        meta = entry[0]
        if "identical_source" in meta or "derived_from" in meta:
            continue
        seen = set()
        for board, n, thread, date, title, author, body in read_posts(entry):
            ident = board, n
            if url in old:
                previous.add(ident)
            if meta.get("batch") != 2:
                prior_round.add(ident)
            if ident not in seen:
                counts[ident] += 1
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
            if ident not in chosen or rank > chosen[ident][0]:
                chosen[ident] = rank, post
    data = []
    for ident, (_, post) in chosen.items():
        data.append([*post, ident not in previous, counts[ident], ident not in prior_round])
    data.sort(key=lambda p: (len(p[3]) == 19, p[3], p[0], p[1]), reverse=True)
    return data


def publish(root, site, past, old, new, copies, stats):
    import json
    from collections import defaultdict

    from build_site import write

    public = site / "public"
    posts = collect_posts(past, old)
    listings = build_listings(past, posts, public)
    stats["directory_only"] = len(listings)
    stats["directory_topics"] = sum(r["thread"] == r["number"] for r in listings)
    stats["round2_new_posts"] = sum(p[11] for p in posts)
    stats["posts_by_board"] = dict(Counter(p[0] for p in posts))
    stats["additional_posts_by_board"] = dict(Counter(p[0] for p in posts if p[9]))
    stats["posts_total"] = len(posts)
    stats["new_posts"] = sum(p[9] for p in posts)
    stats["threads_with_posts"] = len({(p[0], p[2]) for p in posts if p[2]})
    dated = [p[3] for p in posts if len(p[3]) == 19]
    stats["posted_dates"] = [min(dated), max(dated)]
    stats["mobile_only"] = len(posts) - len(dated)
    by_file = defaultdict(list)
    for p in posts:
        by_file[p[7]].append(p)
    for filename, items in by_file.items():
        page = public / filename
        raw = page.read_bytes()
        for board, number, _, date, *_ in items:
            n = str(number).encode()
            if len(date) != 19:
                at = b"]-" + n + b"/"
            elif board == "ai":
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
    write(public / "_assets/listings.js", js("centuryListings", listings))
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
        if "derived_from" in m:
            kind = "verified"
        if m["cdx_sha1"] != m["received_sha1_base32"]:
            if m["file"] in gif_links:
                kind += "-gif"
            elif (m["cdx_sha1"], m["sha256"]) in encoded:
                kind += "-decoded"
            else:
                kind += "-diff"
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

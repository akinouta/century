"""Reproduce public Child Forum quotation views only when the entire payload matches CDX.

No generated response is included in a WARC. Each input is a saved mode=all response
for this topic. Vary the display order and pre-filled reply fields, keeping the post
cards themselves intact. If even a single byte differs from the CDX digest, discard it.
"""

import base64
import hashlib
import re
from collections import defaultdict
from urllib.parse import parse_qs, urlsplit

from build_history import file_for
from build_site import body_for
from collect import alias

FORM = b'<a name="F"><table width=90% align=center>'
TABLE = b"<table width=90% bgcolor=#FFFFFF cellspacing=0 cellpadding=0 border=0>"
DIVIDER = TABLE + b"\n<tr><th colspan=2><hr width=90%></th></tr>\n"
HEADING = b"<tr><td width=95%><ul><br><b>\n"
CARD = re.compile(
    rb"<font color=#FB8D64>\[(\d+)\]</font>\s*<font color=#7275EF>(.*?)</font>.*?<ul><br>(.*?)</ul></ul>",
    re.S,
)


def query(url):
    u = urlsplit(url)
    if u.path != "/bbs2/cf.cgi":
        return None
    q = parse_qs(u.query)
    if q.get("mode") != ["all"] or "namber" not in q:
        return None
    return {k: v[0].encode("ascii") for k, v in q.items()}


def split_page(raw, reverse):
    try:
        head_end = raw.index(b"]</b><hr width=90%>\n") + len(b"]</b><hr width=90%>\n")
        footer = raw.index(b"<!--" + "著作権表示".encode("cp932"))
        start = raw.index(FORM) if reverse else raw.index(b"<br><br>" + FORM)
        form_end = raw.index(b"</form></div>\n", start) + len(b"</form></div>\n")
        form = raw[start:form_end]
        table = raw[form_end:footer] if reverse else raw[head_end:start]
        card_start = table.index(HEADING)
        card_end = table.index(b"</center><ul>")
    except ValueError:
        return
    cards = {}
    for part in table[card_start:card_end].split(DIVIDER):
        m = CARD.search(part)
        if not m or not part.startswith(HEADING):
            return
        cards[m[1]] = (m[2], m[3], part)
    if not cards:
        return
    return raw[:head_end], table[:card_start], cards, table[card_end:], form, raw[footer:]


def ordered(parts, rev, change):
    head, table, cards, end, form, foot = parts
    if change:
        # Child Forum puts the form above the newest post or below the oldest-first list.
        alt = (
            "親トピックをトピックトップへ"
            if rev == b"1"
            else "最新記事及び返信フォームをトピックトップへ"
        )
        toggle = b"0" if rev == b"1" else b"1"
        head = re.sub(
            rb'&rev=[01]">\n[^\n]+</a>\n',
            lambda m: b"&rev=" + toggle + b'">\n' + alt.encode("cp932") + b"</a>\n",
            head,
        )
        table = (b"<center>" if rev == b"1" else b"") + table.removeprefix(b"<center>")
        form = (b"<br><br>" if rev == b"0" else b"") + form.removeprefix(b"<br><br>")
        form = form.replace(b"</center><blockquote>", b"<blockquote>")
        if rev == b"0":
            form = form.replace(b"<blockquote>", b"</center><blockquote>", 1)
        cards = dict(reversed(list(cards.items())))
    group = table + DIVIDER.join(v[2] for v in cards.values()) + end
    return head, re.sub(rb"&rev=[01]", b"&rev=" + rev, group), form, foot


def candidates(parts, source, target):
    rev = target.get("rev", b"0")
    cards = parts[2]
    head, table, form, foot = ordered(parts, rev, source.get("rev", b"0") != rev)
    quote = target.get("mo")
    if quote and quote not in cards:
        return
    latest = max(cards, key=int)
    subject, body, _ = cards[quote or latest]
    text = b""
    if quote:
        unstyled = re.sub(rb"<[^>]*>", b"", body.replace(b"<br>", b"\r"))
        text = b"&gt; " + unstyled.replace(b"\r", b"\r&gt; ")
    form = re.sub(
        rb"(<textarea[^>]*>).*?(</textarea>)", lambda m: m[1] + text + m[2], form, flags=re.S
    )
    subject = re.sub(rb"^Re\[\d+\]: ", b"", subject)
    parent = target["namber"]
    head = re.sub(rb"&namber=\d+", b"&namber=" + parent, head)
    # Old revisions sometimes populate the form using the last post as its parent.
    for number in sorted({parent, latest}):
        page = re.sub(rb"(&mo=\d+&namber=)\d+", lambda m, number=number: m[1] + number, table)
        frm = re.sub(rb"name=type value=\d+", b"name=type value=" + number, form)
        for depth in range(1, min(len(cards) + 2, 12)):
            title = b"Re[%d]: " % depth + subject
            titled = re.sub(
                rb'(name="d_may"[^>]*?value=")[^"]*', lambda m, title=title: m[1] + title, frm
            )
            for level in sorted({depth, 1, 2, 3, 4, 5}):
                reply = re.sub(
                    rb"name=space value=\d+", b"name=space value=%d" % (level * 15), titled
                )
                for candidate in dict.fromkeys([reply, reply.replace(b"&gt; &gt; ", b"&gt;&gt;")]):
                    yield head + (candidate + page if rev == b"1" else page + candidate) + foot


def verified(past, rows, cache):
    by_topic = defaultdict(list)
    for addr, (meta, path) in sorted(past.items()):
        q = query(meta["original_url"])
        if not q or "identical_source" in meta:
            continue
        parts = split_page(body_for((meta, path)), q.get("rev") == b"1")
        if parts:
            by_topic[q["namber"]].append((addr, q, parts))
    matches = {}
    for addr, row in sorted(rows.items()):
        if addr in past or row[5] in matches:
            continue
        target = query(row[2])
        if not target:
            continue
        expected = base64.b32decode(row[5])
        for origin, source, parts in by_topic[target["namber"]]:
            body = next(
                (
                    b
                    for b in candidates(parts, source, target)
                    if hashlib.sha1(b).digest() == expected
                ),
                None,
            )
            if body is None:
                continue
            meta = {
                "url": addr,
                "original_url": row[2],
                "capture_utc": row[1],
                "cdx_sha1": row[5],
                "received_sha1_base32": row[5],
                "sha256": hashlib.sha256(body).hexdigest(),
                "size": len(body),
                "headers": {"content-type": "text/html"},
                "derived_from": origin,
            }
            path = cache / alias(addr)
            meta["file"] = file_for(addr, meta)
            path.write_bytes(body)
            matches[row[5]] = meta, path
            break
    return matches

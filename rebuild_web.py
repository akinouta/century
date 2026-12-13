"""Produce a self-contained website from the frozen Century archive, entirely offline."""

import argparse
import hashlib
import json
import posixpath
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, quote, urljoin, urlsplit

from build_history import build, key, time_value
from build_site import ATTR, XREA_JS, body_for, convert, filename, mirror, rel, write
from collect import HOME, charset
from dictionary_archive import publish_dictionary
from forum import publish
from restore import extract
from wayback import extend
from web_server import request_key

ROOT = Path(__file__).resolve().parent
CHECKSUMS = "original.sha256"


def check_sources(root, *, expanded=False):
    entries = (root / CHECKSUMS).read_text(encoding="ascii").splitlines()
    if expanded:
        entries.extend((root / "supplement.sha256").read_text(encoding="ascii").splitlines())
    for line in entries:
        expected, name = line.split("  ", 1)
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Preservation source has changed: " + name)
    print(f"Verified {len(entries)} archives, indexes, templates and reference files")


def save_json(path, value):
    write(path, (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode())


def relocate(data, source, destination):
    """Change only relative URLs when copying an archived page out of _history/."""

    def moved(match):
        raw = next(x for x in match.groups()[3:] if x is not None)
        if not raw or raw.startswith(("#", "//")) or urlsplit(raw).scheme:
            return match[0]
        original = posixpath.normpath(posixpath.join(posixpath.dirname(source), raw))
        return match[1] + match[2] + match[3] + '"' + rel(destination, original) + '"'

    return ATTR.sub(moved, data.decode("latin1")).encode("latin1")


def note(data, label, link, text="保存資料"):
    notice = (
        '<div style="margin:5px auto 10px;text-align:center;color:#555;'
        'font:12px/1.6 sans-serif">［復元版］'
        + label
        + '　<a target="_top" href="'
        + link
        + '">'
        + text
        + "</a></div>"
    )
    body = re.search(rb"(?i)<body\b[^>]*>", data)
    if not body:
        raise ValueError("Missing body for archive note")
    return data[: body.end()] + notice.encode(charset(data)) + data[body.end() :]


def missing(public, file, label, message, options):
    """A clearly labelled gap in the new edition, with links to genuine related material."""
    links = "".join(f'<p><a href="{rel(file, target)}">{name}</a></p>' for name, target in options)
    html = f"""<!doctype html>
<html lang="ja"><meta charset="utf-8"><title>{label} | Century</title>
<body link="#000000" vlink="#000000"><center><table width="90%"><tr><td align="center">
<p><img src="{rel(file, "img/HPcentury-2.gif")}" width="139" alt="Century"></p>
<p><b>{label}</b></p>
<small>［復元版からのお知らせ］<br><br>{message}<br><br>{links}</small>
</td></tr></table></center></body></html>"""
    write(public / file, html.encode())


# An archived forum index often points at an empty reply form. The alternate
# full-text view includes serial numbers and bodies of several threads at once.
TOPIC = re.compile(rb'(?i)(<a href=")([^"]*)("><img [^>]*alt="TOPIC">\s*)([^<]*)</a>')
HEADING = re.compile(
    rb"(?i)<font color=#FB8D64>\[(\d+)\]</font>\s*<font color=#7275EF>([^<]*)</font>"
)


def link_questions(public, past, files, routes):
    full = {}
    menus = []
    for address, entry in sorted(past.items(), reverse=True):
        u = urlsplit(entry[0]["original_url"])
        if u.path != "/bbs2/cf.cgi":
            continue
        file = files[address]
        mode = parse_qs(u.query).get("mode", [""])[0]
        if not mode:
            menus.append((entry, file))
        if mode != "alk":
            continue
        data = (public / file).read_bytes()
        for item in HEADING.finditer(data):
            number, title = item.groups()
            candidate = (time_value(entry[0]["capture_utc"]), file)
            full.setdefault(number, []).append((title, candidate))
        data = HEADING.sub(
            lambda match: match[0].replace(b"<font ", b'<font id="topic-' + match[1] + b'" ', 1),
            data,
        )
        write(public / file, data)

    def link_menu(entry, file):
        original = list(TOPIC.finditer(body_for(entry)))
        data = (public / file).read_bytes()
        if [m[4] for m in original] != [m[4] for m in TOPIC.finditer(data)]:
            raise ValueError("Unrecognized question menu format: " + file)
        stamp = time_value(entry[0]["capture_utc"])
        targets = {}
        items = iter(original)

        def repair(match):
            raw = next(items)
            u = urljoin(entry[0]["original_url"], raw[2].decode("ascii"))
            query = parse_qs(urlsplit(u).query)
            if query.get("mode") != ["all"] or "namber" not in query:
                return match[0]
            number = query["namber"][0]
            title = raw[4]
            matches = [
                c
                for label, c in full.get(number.encode("ascii"), [])
                if label == title or (title.endswith(b"..") and label.startswith(title[:-2]))
            ]
            if not matches:
                return match[0]
            # Never use a post number alone. Both number and original title must match.
            _, source = min(matches, key=lambda c: (abs(c[0] - stamp), c[1]))
            target = source + "#topic-" + number
            targets[number] = target
            routes["captures"].setdefault(request_key(u), "/" + target)
            return match[1] + rel(file, target).encode("ascii") + match[3] + title + b"</a>"

        write(public / file, TOPIC.sub(repair, data))
        return targets

    return {file: link_menu(entry, file) for entry, file in menus}


def assemble(out, live, past, names, archive):
    public = out / "public"
    by_url = {key(url): path for url, path in names.items() if live[url][0]["status"] == 200}
    historical = sorted((v[0] for v in past.values()), key=lambda m: m["capture_utc"])
    files = {m["url"]: m["file"] for m in historical}
    latest = {key(m["original_url"]): m for m in historical}
    early_path = "/bbs/index.cgi?no=1"
    has_early = key(urljoin(HOME, early_path)) in latest
    has_rooms = key(HOME + "aichat/rooms.html") in latest
    routes = {"aliases": {}, "captures": {}}
    provenance = {}

    def archive_copy(path, file):
        row = latest[key(urljoin(HOME, path))]
        if path == "/bbs/" and has_early:
            # Keep the original working 2006 entrance. Later copies remain in
            # the archive, including the site's last pages of unsolicited posts.
            row = next(
                m
                for m in reversed(historical)
                if key(m["original_url"]) == key(HOME + "bbs/")
                and m["capture_utc"].startswith("20060526")
            )
        if path == "/chat/":
            # A later capture is the site's maintenance notice. Preserve it in the
            # catalogue and use the actual chat frameset for the working entrance.
            row = next(
                m
                for m in reversed(historical)
                if key(m["original_url"]) == key(HOME + "chat/")
                and b"<frame " in body_for(past[m["url"]]).lower()
            )
        source = files[row["url"]]
        data = (public / source).read_bytes()
        if source.endswith(".html"):
            data = relocate(data, source, file)
        provenance[file] = {
            "source": row["url"],
            "capture_utc": row["capture_utc"],
            "original": row["original_url"],
            "local_snapshot": source,
        }
        by_url[key(urljoin(HOME, path))] = file
        return data

    def shortcut(path, target):
        by_url[key(urljoin(HOME, path))] = target
        routes["aliases"][path] = "/" + target

    # Restore normal entry points first. No POST requests or active CGI are needed.
    for address, name in names.items():
        u = urlsplit(address)
        if address.startswith(HOME) and u.path.endswith(".shtml"):
            shortcut(u.path, name)
    for row in historical:
        u = urlsplit(row["original_url"])
        if u.hostname in ("century.st", "www.century.st") and u.path.endswith((".cgi", ".php")):
            routes["captures"][request_key(row["original_url"])] = "/" + files[row["url"]]

    for row in historical:
        url = urlsplit(row["original_url"])
        if url.path in ("/bbs/index.cgi", "/bbs/ibbsk.cgi") and url.query == "mode=ran&no=0":
            target = public / row["file"]
            day = row["capture_utc"]
            link = rel(row["file"], "archive.html") + "#view=past&amp;q=mode%3Dran"
            raw = note(
                target.read_bytes(),
                f"{day[:4]}年{day[4:6]}月{day[6:8]}日保存の発言ランクです。",
                link,
                "ほかの保存日",
            )
            write(target, raw)

    questions = link_questions(public, past, files, routes)
    chat_links = {}
    if has_rooms:
        for name in (
            "menu.html",
            "main.html",
            "rooms.html",
            "kouza.html",
            "room1/index.html",
            "room2/index.html",
        ):
            k = key(HOME + "aichat/" + name)
            if k in latest:
                chat_links[k] = "aichat/" + name

    def local_chat_links(data, dest):
        for row in historical:
            k = key(row["original_url"])
            if k in chat_links:
                data = data.replace(
                    rel(dest, row["file"]).encode(), rel(dest, chat_links[k]).encode()
                )
        return data

    if has_rooms:
        for k, dest in chat_links.items():
            if dest in ("aichat/main.html", "aichat/menu.html"):
                continue
            data = local_chat_links(archive_copy(k[1], dest), dest)
            if dest.endswith("/index.html"):
                data = note(
                    data,
                    "当時の入室案内です。保存版では入室できません。",
                    "../rooms.html",
                    "ルーム説明",
                )
                data = data.replace(b'href="#"', 'aria-disabled="true"'.encode())
            elif dest == "aichat/rooms.html":
                data = note(
                    data,
                    "当時のルーム説明です。現在は入室できません。",
                    "../chat/index.html",
                    "2004年のチャット記録",
                )
            write(public / dest, data)

    for path, dest in (
        ("/bbs/g1.gif", "bbs/g1.gif"),
        ("/img/20170820_gakuyahana.jpg", "img/20170820_gakuyahana.jpg"),
        ("/faq.htm", "faq.htm"),
        ("/bbs/nb1.html", "bbs/nb1.html"),
        ("/chat/", "chat/index.html"),
        ("/aichat/main.html", "aichat/main.html"),
        ("/aichat/menu.html", "aichat/menu.html"),
        ("/aichat/", "aichat/index.html"),
        ("/bbs/", "bbs/index.html"),
        ("/bbs2/cf.cgi", "bbs2/index.html"),
    ):
        data = archive_copy(path, dest)
        capture = provenance[dest]["capture_utc"]
        stamp = f"{capture[:4]}年{int(capture[4:6])}月{int(capture[6:8])}日"
        if path in ("/bbs/", "/bbs2/cf.cgi", "/bbs/nb1.html", "/faq.htm"):
            category = {
                "/bbs/": "aibbs",
                "/bbs2/cf.cgi": "问答板",
                "/bbs/nb1.html": "aibbs",
                "/faq.htm": "其他旧页",
            }[path]
            link = rel(dest, "archive.html") + "#view=past&amp;category=" + quote(category)
            msg = stamp + "の保存資料です。閲覧専用です。"
            if path == "/bbs2/cf.cgi":
                msg = stamp + "の質問回答BBS（cf.cgi）を表示しています。閲覧専用です。"
            data = note(data, msg, link, "ほかの記録")
        elif path == "/aichat/" and has_rooms:
            data = local_chat_links(data, dest)
            if b"rooms.html" not in data:
                raise ValueError("Unexpected historical chat frames")
        elif path == "/aichat/":
            # The rooms listing was not archived. Use the original instructions as the start page.
            if data.count(b'src="data:,"') != 1:
                raise ValueError("Review missing room frame")
            data = data.replace(b'src="data:,"', b'src="main.html"')
            menu = rel(dest, files[latest[key(HOME + "aichat/menu.html")]["url"]])
            data = data.replace(menu.encode(), b"menu.html")
            provenance[dest]["substitution"] = "rooms.html 缺失，右框显示 2006 年的聊天须知。"
        elif path == "/aichat/menu.html":
            if has_rooms:
                data = local_chat_links(data, dest)
                data = data.replace(b'href="main.html" target="rooms"', b'href="main.html"')
                data = re.sub(
                    rb'(<a\b[^>]*?)href="((?:main|kouza|rooms|room[12]/index)\.html)"',
                    rb'\1href="\2" target="rooms"',
                    data,
                )
            main = rel(dest, files[latest[key(HOME + "aichat/main.html")]["url"]])
            data = data.replace(
                b'href="' + main.encode() + b'"', b'href="main.html" target="rooms"'
            )
            data = data.replace(b'target="_top" href="#"', b'target="_top" href="../index.html"')
            data = re.sub(rb'(?i)\s+on(?:load|click)="[^"]*"', b"", data)
            data = data.replace(
                b"</body>",
                (
                    '<div style="font-size:12px;margin:18px 6px">［復元版・閲覧専用］<br>'
                    '<a target="a" href="../chat/index.html">2004年のチャット記録</a><br>'
                    '<a target="_top" href="../archive.html#view=past&amp;category='
                    + quote("聊天室")
                    + '">保存資料一覧</a></div></body>'
                ).encode(charset(data)),
            )
        elif path == "/aichat/main.html":
            if has_rooms:
                data = local_chat_links(data, dest)
            data = note(
                data,
                stamp + "のご利用案内です。現在は入室できません。",
                "../archive.html#view=past&amp;category=" + quote("聊天室"),
            )
        if dest.endswith(".html") and b'href="#"' in data:
            data = data.replace(
                b'href="#"',
                'aria-disabled="true" title="閲覧専用・リンク先未収録"'.encode(charset(data)),
            )
        write(public / dest, data)

    shortcut("/bbs2/cf.cgi", "bbs2/index.html")
    routes["captures"].pop("/bbs2/cf.cgi", None)
    shortcut("/bbs2/cf1.cgi", "bbs2/index.html")
    if has_early:
        early_file = "bbs/sakidori.html"
        data = archive_copy(early_path, early_file)
        day = provenance[early_file]["capture_utc"]
        data = note(
            data,
            f"{day[:4]}年{day[4:6]}月{day[6:8]}日保存・閲覧専用です。",
            "../forum.html#board=early",
            "先取りBBSの投稿を読む",
        )
        data = data.replace(
            b'href="#"',
            'aria-disabled="true" title="閲覧専用・リンク先未収録"'.encode(charset(data)),
        )
        write(public / early_file, data)
        shortcut(early_path, early_file)
        routes["captures"].pop(early_path, None)
        # Retain links saved against the former placeholder URL.
        write(public / "bbs/missing.html", data)
    else:
        shortcut(early_path, "bbs/missing.html")
    provenance["bbs2/index.html"]["substitution"] = (
        "cf1.cgi 失效，使用原站同一问答板的 cf.cgi 入口。"
    )
    # Reuse only external assets that have an exact archived URL. No substitute for the missing g2.gif.
    for source_key, meta in latest.items():
        if source_key[0] != "www.century.st" and files[meta["url"]].endswith((".jpg", ".gif")):
            by_url[source_key] = files[meta["url"]]

    if not has_early:
        missing(
            public,
            "bbs/missing.html",
            "先取りBBS",
            "この掲示板の本文は保存できませんでした。",
            [("BBS メニュー", "bbsmenu.html"), ("aibbs", "bbs/index.html")],
        )
    missing(
        public,
        "s01304.htm",
        "僕たちは...",
        "原サイトの曲紹介ページは空でした。",
        [
            ("収録アルバムの曲目を見る", "disco-album.htm#track-s01304"),
            ("曲一覧", "songmenu-album.htm"),
        ],
    )
    missing(
        public,
        "radiomenu.htm",
        "RADIOMANIA",
        "元のメニューが残っていないため、保存されたラジオ出演記録を掲載します。",
        [(p.stem[-4:] + "年", p.name) for p in sorted(public.glob("p-radio????.htm"))],
    )
    missing(
        public,
        "restricted.html",
        "Century",
        "このページは会員専用または認証が必要なため、保存していません。",
        [("ファンクラブのご案内", "fc/index.html"), ("サイトについて", "about.html")],
    )
    missing(
        public,
        "unavailable.html",
        "Mitsuse Planet Jam",
        "元のリンク先にアクセスできませんでした。",
        [("過去のニュース", "pastinfo.htm")],
    )
    by_url[key(HOME + "radiomenu.htm")] = "radiomenu.htm"
    by_url[key(HOME + "URL/http:/www.m-pj.jp/")] = "unavailable.html"
    restricted = json.loads((archive / "gaps.json").read_text(encoding="utf-8"))["uncollected"]
    for url in restricted:
        by_url[key(url)] = "restricted.html"
        routes["captures"][request_key(url)] = "/restricted.html"

    def resolve(url, attr):
        dest = key(url)
        target = by_url.get(dest)
        if target and target.startswith("_history/") and attr == "src":
            row = latest[dest]
            provenance[target] = {
                "source": row["url"],
                "original": row["original_url"],
                "capture_utc": row["capture_utc"],
            }
        return target

    for url, pair in live.items():
        meta = pair[0]
        if (
            meta["status"] != 200
            or not meta["size"]
            or meta["headers"].get("content-type") != "text/html"
        ):
            continue
        name = names[url]
        data = convert(body_for(pair), url, name, resolve)
        if name == "l031223.htm":
            # Keep both dated set lists accessible without mixing their contents.
            earlier = next(
                (
                    m
                    for m in historical
                    if m["capture_utc"] == "20040201045731" and key(m["original_url"]) == key(url)
                ),
                None,
            )
            if earlier:
                snapshot = earlier["file"]
                data = note(
                    data, "現行版の保存資料です。", rel(name, snapshot), "2004年2月1日保存の旧版"
                )
                old = public / snapshot
                write(
                    old,
                    note(
                        old.read_bytes(),
                        "2004年2月1日保存の旧版です。",
                        rel(snapshot, name),
                        "現行版の保存資料",
                    ),
                )
        if name == "disco-album.htm":
            track = "僕たちは...".encode(charset(data))
            if data.count(track) != 1:
                raise ValueError("Album track not found")
            data = data.replace(track, b'<span id="track-s01304">' + track + b"</span>")
        if name == "fc/join/form2.html":
            data = re.sub(rb"(?i)<(input|button|textarea|select)\b", rb"<\1 disabled", data)
            data = note(
                data, "保存された申込用紙です。入力・送信はできません。", "../index.html", "FC"
            )
        if name == "about.html":
            # The existing 512x233 image contains the actual 21 Nov 2002 launch announcement.
            pattern = b'src="data:," width="512" height="233"'
            if pattern not in data:
                raise ValueError("Check the archived launch image before substituting")
            data = data.replace(pattern, b'src="img/bbs_20021121_02.gif" width="512" height="233"')
            provenance[name] = {
                "substitution": "原引用的 bbs_20021121_02a.gif 已丢失。此处借用同页的 bbs_20021121_02.gif，内容是开站公告，尺寸与预留位置一致。"
            }
        write(public / name, data)

    script = public / XREA_JS
    write(script, script.read_bytes().replace(b"if (parent === null)", b"if (!parent)"))
    save_json(out / "routes.json", routes)
    save_json(
        out / "sources.json",
        {
            "recovered": provenance,
            "question_links": questions,
            "missing": [
                "/bbs/g2.gif",
                *([] if has_early else [early_path]),
                "/radiomenu.htm",
                "/s01304.htm",
                *([] if has_rooms else ["/aichat/rooms.html"]),
                "/img/bbs_20021121_02a.gif",
            ],
            "access_restricted": list(restricted),
            "notes": {
                "s01304.htm": "原响应为空，附原站唱片页第六首的定位链接。",
                "radiomenu.htm": "原菜单缺失，根据已保存的 p-radio 年份页面列出可阅读的原文。",
                "bbs/missing.html": (
                    "旧链接，现已接回先取りBBS的公开快照。"
                    if has_early
                    else "先取りBBS 没有可核对的公开正文。"
                ),
                "fc/join/form2.html": "保留表单样式和文字，已停用输入和提交。",
                "unavailable.html": "原站的 Mitsuse Planet Jam 链接错误，保留说明。",
                "question_links": "按原问答板主题编号和标题定位至最接近日期的全文页，保留原有删除标记。",
            },
        },
    )


def linked_media(source, cache, site, past, stats):
    """Resolve specific public image links in old pages against verified live responses."""
    from PIL import Image

    names = {
        "img/aichan_asu0302.gif": ("川嶋あい辞典", "あすか画伯の新作「あいちゃん」"),
        "img/asuka_kamehameha.jpg": ("川嶋あい辞典", "あすか画伯のカメハメハ大王"),
        "err_0aa.gif": ("聊天室", "調整中 · ようこそ、いらっしゃいました。"),
        "err_1aa.gif": ("聊天室", "調整中 · どうしましょう！！"),
        "err_2aa.gif": ("聊天室", "調整中 · だめですこのパソコン"),
        "_assets/banner328_60_01.jpg": ("论坛", "川嶋あいチャリティーソング · クリック募金"),
    }
    retrieved = extract(source / "supplement", "linked-images", cache)
    by_file = {p[0]["file"]: p for p in past.values()}
    linked = {}
    gallery = []
    for url, (m, path) in retrieved.items():
        if m["status"] != 200:
            continue
        file = m["file"]
        if file != filename(m) or file not in names or (site / file).exists():
            raise ValueError("Unexpected local image " + url)
        page = past[m["example_capture"]] if "example_capture" in m else by_file[m["example_file"]]
        if page[0]["original_url"] != m["linked_from"] or Path(file).name.encode() not in body_for(
            page
        ):
            raise ValueError("Missing original reference " + url)
        with Image.open(path) as image:
            if list(image.size) != m["dimensions"] or image.format not in ("GIF", "JPEG"):
                raise ValueError("Unexpected image content " + url)
            image.load()
        write(site / file, path.read_bytes())
        linked[key(url)] = file
        group, label = names[file]
        stamp = m["time"][:10].replace("-", "")
        gallery.append(
            [group, stamp, file, label, url, False, "linked-live", None, page[0]["file"]]
        )
    if set(linked.values()) != set(names):
        raise ValueError("Incomplete linked images")
    stats["linked_images"] = len(gallery)
    gallery.sort(key=lambda r: list(names).index(r[2]))
    write(
        site / "_assets/linked-images.js",
        (
            "window.centuryImages="
            + json.dumps(gallery, ensure_ascii=False, separators=(",", ":"))
            + ";\n"
        ).encode(),
    )
    # Twelve early phone pages use index.html for 戻. The site's public mobile
    # home survives at index.htm and the former URL now responds with 404.
    linked[key(HOME + "i/index.html")] = "i/index.htm"
    return linked


def rebuild(output, source=ROOT, *, expanded=True):
    check_sources(source, expanded=expanded)
    output = output.resolve()
    if output.exists():
        raise FileExistsError(f"Choose a new directory: {output}")
    output.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        staged = work / "ready"
        archive = source / "archive"
        cache = work / "payloads"
        cache.mkdir()
        live = extract(archive, "century", cache)
        past = extract(archive, "history", cache)
        if expanded:
            stats, copies, new, old, recipes, outstanding, dates = extend(source, cache, live, past)
        (work / "archive").mkdir()
        for name in ("century.json", "sources.cdx.json"):
            shutil.copyfile(archive / name, work / "archive" / name)
        names, _ = mirror(live, work / "site")
        linked = linked_media(source, cache, work / "site", past, stats) if expanded else None
        build(past, work, render_banners=expanded, linked_files=linked)
        staged.mkdir()
        (work / "site").rename(staged / "public")
        assemble(staged, live, past, names, archive)
        if expanded:
            publish(source, staged, past, old, new, copies, stats)
            publish_dictionary(source, staged, past, stats, relocate)
            save_json(staged / "recovery.json", stats)
            save_json(staged / "identical-sources.json", copies)
            save_json(staged / "quotation-sources.json", recipes)
            save_json(staged / "unmatched.json", outstanding)
            save_json(staged / "verified-dates.json", dates)
        shutil.copyfile(ROOT / "web_server.py", staged / "serve.py")
        shutil.copyfile(source / CHECKSUMS, staged / CHECKSUMS)
        guide = ROOT / ("WEBSITE.md" if expanded else "WEBSITE-v0.md")
        shutil.copyfile(guide, staged / "README.md")
        check_sources(source, expanded=expanded)
        staged.rename(output)
    print("Website ready:", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "website")
    parser.add_argument("--v0", action="store_true", help="Use only the original two WARC files")
    args = parser.parse_args()
    rebuild(args.output, expanded=not args.v0)

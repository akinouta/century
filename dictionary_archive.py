"""Reassemble the public pre-2007 Century dictionary from exact historical snapshots."""

import json
import re
from collections import Counter, defaultdict
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from lxml import html

from build_site import body_for, write

WORD = re.compile(rb'<a href="index\.cgi\?action=view&(?:amp;)?data=(\d+)">([^<]*)</a>', re.I)
GROUP = re.compile(rb'<a href="index\.cgi\?action=(\w+)_k&(?:amp;)?g=(\d+)">([^<]+)</a>', re.I)
SECTIONS = {"aiu": "行のデータ", "bun": "のデータ", "kosin": ""}
ORDER = {"aiu": "あいうえお順", "bun": "分類別", "kosin": "更新順"}


def restore_characters(raw):
    """The old keyword linker could match across two EUC-JP characters.

    Drop only the interposed anchor when it splits a character. No bytes of
    the displayed text are added or removed. Keep the untouched HTTP body.
    """
    dropped = []
    while True:
        try:
            # This edition also uses NEC extension glyphs such as №.
            # Check character boundaries with their two-byte mapping.
            raw.decode("euc_jis_2004")
            return raw, dropped
        except UnicodeDecodeError as exc:
            link = WORD.match(raw, exc.start + 1)
            if not link:
                # Preserve other errors literally, even on a malformed page.
                return raw, dropped
            dropped.append(int(link[1]))
            raw = raw[: link.start()] + link[2] + raw[link.end() :]


def dictionary_page(data):
    data, _ = restore_characters(data)
    if re.search(rb"(?i)<meta[^>]*charset\s*=", data[:1500]):
        return data
    return re.sub(rb"(?i)(<head>)", rb'\1<meta charset="EUC-JP">', data, count=1)


def details(raw):
    data, removed = restore_characters(raw)
    try:
        decoded = data.decode("euc_jp")
    except UnicodeDecodeError:
        decoded = data.decode("euc_jis_2004")
    page = html.fromstring(decoded)
    fields = {}
    sections = []
    for tr in page.xpath("//tr"):
        cells = tr.xpath("./td")
        if len(cells) != 2:
            continue
        key = cells[0].text_content().strip()
        if key in ("項目名", "読み", "分類"):
            fields[key] = cells[1].text_content().strip()
        elif key:
            notes = [line.text_content().strip() for line in cells[1].xpath(".//li")]
            notes = [line for line in notes if line]
            if notes:
                sections.append([key, notes])
    if not fields.get("項目名") or not sections:
        raise ValueError("Unexpected public dictionary entry")
    return dict(
        name=fields["項目名"],
        reading=fields.get("読み", ""),
        category=fields.get("分類", ""),
        sections=sections,
        split_links=removed,
    )


def group_headings(raw):
    return [
        unescape(w.decode("euc_jp")).removeprefix("○") for w in re.findall(rb"<u>([^<]+)</u>", raw)
    ]


def publish_dictionary(root, site, past, stats, relocate):
    public = site / "public"
    entries = defaultdict(dict)
    labels = defaultdict(dict)
    categories = {}
    frames = []
    menus = []
    all_groups = defaultdict(list)
    files = {}
    titles = {}
    sources = {}
    for _, pair in sorted(past.items()):
        m = pair[0]
        u = urlsplit(m["original_url"])
        if not u.path.startswith("/dic/"):
            continue
        stamp = m["capture_utc"]
        if stamp >= "20070427000000" or u.hostname not in ("www.century.st", "century.st"):
            raise ValueError("Not in the early public dictionary")
        file = m["file"]
        sources[file] = dict(
            stamp=stamp, address=m["original_url"], capture=m["url"], cdx_sha1=m["cdx_sha1"]
        )
        if u.path == "/dic/":
            frames.append((stamp, file))
        if u.path != "/dic/index.cgi":
            continue
        q = parse_qs(u.query)
        action = q.get("action", [""])[0]
        raw = body_for(pair)
        if not action and b"<frameset " in raw.lower():
            continue
        if action == "view":
            n = int(q["data"][0])
            fields = details(raw)
            titles[file] = fields["name"] + "（" + fields["reading"] + "）"
            files[Path(file).name] = n
            row = dict(source=file, stamp=stamp, **fields)
            previous = entries[n].get(m["cdx_sha1"])
            # Prefer the first exact, directly retrieved example for each version.
            if not previous or ("identical_source" not in m and previous["reused"]):
                entries[n][m["cdx_sha1"]] = dict(row, reused="identical_source" in m)
        else:
            order = action.partition("_")[0]
            if order in SECTIONS:
                titles[file] = ORDER[order]
            menus.append((stamp, file, raw))
            if action.endswith("_i"):
                for label in group_headings(raw):
                    all_groups[order, label].append((stamp, file))
            for word in WORD.finditer(raw):
                n = int(word[1])
                name = unescape(word[2].decode("euc_jp")).strip()
                value = raw[word.end() :].split(b"<br>", 1)[0].decode("euc_jp")
                value = re.sub("<[^>]+>", "", value)
                parts = re.fullmatch(r"\((\d+)\)☆?\((\d{4}/\d+/\d+,\d+:\d+)\)", value)
                if not parts:
                    raise ValueError(f"Malformed dictionary date for {n}")
                record = dict(
                    name=name, source=file, stamp=stamp, updated=parts[2], count=int(parts[1])
                )
                label = (name, record["updated"], record["count"])
                if label not in labels[n] or stamp > labels[n][label]["stamp"]:
                    labels[n][label] = record
                if order == "bun":
                    headings = group_headings(raw[: word.start()])
                    if headings:
                        group = headings[-1].removesuffix("のデータ")
                        if n not in categories or stamp > categories[n][0]:
                            categories[n] = (stamp, group, file)
    if not frames:
        return
    preferred = {}
    data = []
    for n in sorted(set(labels) | set(entries)):
        versions = sorted(entries[n].values(), key=lambda r: r["stamp"], reverse=True)
        if versions:
            preferred[n] = versions[0]["source"]
        views = sorted(labels[n].values(), key=lambda r: r["stamp"], reverse=True)
        primary = views[0] if views else None
        if not versions and n in categories:
            primary.update(category=categories[n][1], category_source=categories[n][2])
        data.append(dict(number=n, menu=primary, older_menus=views[1:], versions=versions))

    # convert() disarms the original base tag. Restore the named right frame
    # only for links pointing to a known local entry. Unavailable subdivisions
    # go to the identical heading of the closest full historical list.
    repaired = 0
    for stamp, file, raw in menus:
        page = public / file
        payload = page.read_bytes()
        for label in group_headings(raw):
            marker = b"<u>" + ("○" + label).encode("euc_jp") + b"</u>"
            if payload.count(marker) != 1:
                raise ValueError("Ambiguous dictionary section")
            tag = f'<span id="group-{group_headings(raw).index(label)}"></span>'.encode()
            payload = payload.replace(marker, tag + marker)
        for g in GROUP.finditer(raw):
            order = g[1].decode("ascii")
            if order not in SECTIONS:
                continue
            label = unescape(g[3].decode("euc_jp")) + SECTIONS[order]
            options = all_groups.get((order, label))
            disabled = b'<a href="#">' + g[3] + b"</a>"
            if not options or disabled not in payload:
                continue
            _, dest = min(options, key=lambda x: (abs(int(x[0]) - int(stamp)), x[0]))
            src_raw = next(s for _, name, s in menus if name == dest)
            href = Path(dest).name + "#group-" + str(group_headings(src_raw).index(label))
            payload = payload.replace(
                disabled, b'<a href="' + href.encode() + b'">' + g[3] + b"</a>", 1
            )
            repaired += 1
        for word in WORD.finditer(raw):
            n = int(word[1])
            if n in preferred:
                continue
            actual = b'<a href="#">' + word[2] + b"</a>"
            if actual not in payload:
                raise ValueError(f"Missing menu entry {n} in {file}")
            ref = f'<a id="term-{n}" target="view" href="../dictionary.html#q=%23{n}">'.encode()
            payload = payload.replace(actual, ref + word[2] + b"</a>", 1)

        def open_in_view(match):
            if match[1].decode("ascii") in files:
                number = files[match[1].decode("ascii")]
                return f'<a id="term-{number}" target="view" href="'.encode() + match[1] + b'">'
            return match[0]

        payload = re.sub(rb'<a href="([0-9a-f-]+\.html)">', open_in_view, payload)
        for word in WORD.finditer(raw):
            n = int(word[1])
            if payload.count(f'id="term-{n}"'.encode()) != 1:
                raise ValueError(f"Ambiguous dictionary reference {file} #{n}")
        back = '<p align="center"><small>［復元版］<a href="../dictionary.html" target="_top">保存項目を検索</a></small></p>'.encode(
            "euc_jp"
        )
        payload = re.sub(rb"(?i)<body\b[^>]*>", lambda m, back=back: m[0] + back, payload, count=1)
        write(page, payload)
    first, source = min(frames)
    alias = "2004/dic/index.html"
    write(public / alias, relocate((public / source).read_bytes(), source, alias))
    report = dict(frame=source, frame_stamp=first, sources=sources, entries=data)
    write(
        site / "dictionary.json",
        (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode(),
    )
    write(
        public / "_assets/dictionary.js",
        (
            "window.centuryDictionary="
            + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            + ";\n"
        ).encode(),
    )
    write(public / "dictionary.html", (root / "supplement/dictionary.html").read_bytes())
    catalogue = public / "_assets/catalogue.js"
    rows = json.loads(catalogue.read_text().split("=", 1)[1].strip().removesuffix(";"))
    for r in rows:
        if r[2] in titles:
            r[3] = "川嶋あい辞典 · " + titles[r[2]]
    write(
        catalogue,
        (
            "window.centuryRecords="
            + json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
            + ";\n"
        ).encode(),
    )
    stats.update(
        dictionary_dates=len(sources),
        dictionary_menu_variants=sum(bool(r["older_menus"]) for r in data),
        dictionary_words=len(preferred),
        dictionary_versions=sum(len(r["versions"]) for r in data),
        dictionary_index_only=len(data) - len(preferred),
        dictionary_group_links=repaired,
        dictionary_split_anchors=sum(len(v["split_links"]) for r in data for v in r["versions"]),
        dictionary_categories=dict(
            Counter(r["versions"][0]["category"] for r in data if r["versions"])
        ),
    )

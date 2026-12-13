"""Integration tests against a fresh restoration, independent of the offline mirror."""

import json
import shutil
import unittest
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit

import httpx
from lxml import html
from PIL import Image
from playwright.sync_api import sync_playwright

from collect import HOME, charset
from rebuild_web import ROOT, check_sources, rebuild
from wayback import digest, index
from web_server import request_key, serve


class Website(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name) / "website"
        rebuild(cls.root)
        cls.public = cls.root / "public"
        cls.routes = json.loads((cls.root / "routes.json").read_text())
        cls.sources = json.loads((cls.root / "sources.json").read_text())

    def test_addresses(self):
        check_sources(ROOT, expanded=True)
        rows = json.loads((ROOT / "archive/century.json").read_text())
        urls = [m for m in rows if m["url"].startswith(HOME) and m["status"] == 200 and m["size"]]
        with serve(self.root) as base, httpx.Client(base_url=base, trust_env=False) as client:
            for row in urls:
                path = urlsplit(row["url"]).path
                response = client.get(path)
                self.assertEqual(response.status_code, 200, path)
                self.assertEqual(response.content, (self.public / row["file"]).read_bytes(), path)
                if row["headers"]["content-type"] == "text/html":
                    self.assertIn("text/html", response.headers["content-type"], path)
            for path, target in self.routes["captures"].items():
                response = client.get(path)
                self.assertEqual(response.status_code, 302, path)
                self.assertEqual(response.headers["location"], target)
                self.assertTrue((self.public / urlsplit(target).path.lstrip("/")).is_file())
            self.assertEqual(client.post("bbs/index.cgi").status_code, 405)
            for path in (
                "routes.json",
                "sources.json",
                "archive/century.warc.gz",
                "serve.py",
                "_history/",
            ):
                self.assertEqual(client.get(path).status_code, 404, path)
            self.assertEqual(
                client.get("bbs2/cf1.cgi").content, (self.public / "bbs2/index.html").read_bytes()
            )

    def test_early_bookmarks(self):
        with serve(self.root) as base, httpx.Client(base_url=base, trust_env=False) as client:
            pages = {
                "mode=res&namber=24&page=0&no=1": "topic=24",
                "mode=res&namber=46&page=40&RES=1-3&H=tp&no=1": "scope=listing&q=%2346",
            }
            for query, fragment in pages.items():
                response = client.get("bbs/index.cgi?" + query)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(
                    response.headers["location"], "/forum.html#board=early&" + fragment
                )
            self.assertEqual(
                client.get("bbs/index.cgi?mode=res&namber=999999&no=1").status_code, 404
            )

    def test_qa_targets(self):
        links = self.sources["question_links"]
        ids = set()
        for menu, entries in links.items():
            data = (self.public / menu).read_bytes()
            for number, dest in entries.items():
                path, fragment = dest.split("#")
                ids.add(number)
                self.assertEqual(fragment, "topic-" + number)
                self.assertIn((Path(path).name + "#" + fragment).encode(), data)
                content = (self.public / path).read_bytes()
                self.assertEqual(content.count(('id="' + fragment + '"').encode()), 1)
        self.assertEqual(len(ids), 104)
        self.assertEqual(sum(map(len, links.values())), 377)

    def test_extended_sources(self):
        report = json.loads((self.root / "recovery.json").read_text())
        responses = json.loads((ROOT / "supplement/additional.json").read_text())
        latest = json.loads((ROOT / "supplement/round2.json").read_text())
        self.assertEqual(len(latest), report["round2_responses"])
        self.assertTrue(all(m["received_sha1_base32"] == m["cdx_sha1"] for m in latest))
        responses.extend(latest)
        third_path = ROOT / "supplement/round3.json"
        third = json.loads(third_path.read_text()) if third_path.is_file() else []
        self.assertEqual(len(third), report["round3_responses"])
        self.assertTrue(all(m["received_sha1_base32"] == m["cdx_sha1"] for m in third))
        responses.extend(third)
        fifth = json.loads((ROOT / "supplement/round5.json").read_text())
        self.assertEqual(len(fifth), report["round5_responses"])
        self.assertEqual(
            sum(m["received_sha1_base32"] == m["cdx_sha1"] for m in fifth), report["round5_exact"]
        )
        self.assertEqual(
            [
                urlsplit(m["original_url"]).path
                for m in fifth
                if m["received_sha1_base32"] != m["cdx_sha1"]
            ],
            ["/dic/bg.gif"],
        )
        responses.extend(fifth)
        sixth = json.loads((ROOT / "supplement/round6.json").read_text())
        self.assertEqual(len(sixth), report["round6_responses"])
        self.assertEqual(len({m["cdx_sha1"] for m in sixth}), len(sixth))
        self.assertTrue(all(m["received_sha1_base32"] == m["cdx_sha1"] for m in sixth))
        self.assertEqual(
            [
                m["original_url"]
                for m in sixth
                if not ("/bbs/index.cgi?" in m["original_url"] and "&IN=" in m["original_url"])
            ],
            ["http://bnr.dff.jp/ai/banner328_60_01.jpg"],
        )
        responses.extend(sixth)
        received = {m["url"] for m in responses}
        old = {m["url"] for m in json.loads((ROOT / "archive/history.json").read_text())}
        inferred = json.loads((self.root / "quotation-sources.json").read_text())
        reused = json.loads((self.root / "identical-sources.json").read_text())
        pending = json.loads((self.root / "unmatched.json").read_text())
        self.assertFalse(pending)
        self.assertEqual(report["unmatched_digests"], 0)
        self.assertEqual(report["unmatched_captures"], 0)
        self.assertEqual(report["matched_digests"], report["indexed_digests"])
        self.assertEqual(report["common_crawl_pending"], 0)
        self.assertEqual(
            report["historical_entries"],
            report["indexed_captures"] + report["common_crawl_records"],
        )
        self.assertTrue(old.isdisjoint(received))
        self.assertTrue((old | received).isdisjoint(inferred))
        self.assertTrue((old | received | inferred.keys()).isdisjoint(reused))
        self.assertEqual(report["new_responses"], len(received))
        self.assertEqual(
            report["historical_entries"],
            len(old)
            + len(received)
            + len(inferred)
            + len(reused)
            + report["verified_dates"]
            + report["common_crawl_records"],
        )
        self.assertEqual(
            report["new_matching_cdx"],
            sum(m["cdx_sha1"] == m["received_sha1_base32"] for m in responses),
        )
        self.assertEqual(
            report["matched_in_warc"] + len(inferred) + len(report["verified_gifs"]) + len(pending),
            report["indexed_digests"],
        )
        self.assertEqual(report["new_matched_v0_digests"] + report["unmatched_v0_digests"], 3419)
        self.assertGreater(len(inferred), 0)
        for entry in inferred.values():
            self.assertIn(entry["derived_from"], old | received)
            self.assertNotIn(entry["cdx_sha1"], pending)
            self.assertTrue((self.public / entry["file"]).is_file())
        up = next(m for m in responses if m["original_url"].endswith("/bbs2/uph.gif"))
        self.assertEqual(
            sha256((self.public / "bbs2/uph.gif").read_bytes()).hexdigest(), up["sha256"]
        )
        self.assertIn(
            Path(up["file"]).name.encode(), (self.public / "bbs2/index.html").read_bytes()
        )
        self.assertTrue(any(m["original_url"].endswith("/pastinfo.htm") for m in responses))
        self.assertTrue(any(m["capture_utc"] == "20170408135234" for m in responses))

    def test_evidence_for_additional_dates(self):
        rows = index()
        report = json.loads((self.root / "recovery.json").read_text())
        dates = json.loads((self.root / "verified-dates.json").read_text())
        self.assertEqual(len(dates), report["verified_dates"])
        self.assertGreaterEqual(len(dates), 334)
        for url, entry in dates.items():
            self.assertEqual(rows[url][5], entry["cdx_sha1"])
            self.assertEqual(rows[entry["source"]][5], entry["cdx_sha1"])
            self.assertNotEqual(url, entry["source"])
            self.assertTrue((self.public / entry["file"]).is_file())
        assignments = [set(dates)]
        for leaf in ("quotation-sources", "identical-sources"):
            assignments.append(set(json.loads((self.root / (leaf + ".json")).read_text())))
        for path in (
            "archive/history.json",
            "supplement/additional.json",
            "supplement/round2.json",
            "supplement/round3.json",
            "supplement/round5.json",
            "supplement/round6.json",
        ):
            if (ROOT / path).is_file():
                assignments.append({r["url"] for r in json.loads((ROOT / path).read_text())})
        outstanding = json.loads((self.root / "unmatched.json").read_text())
        assignments.append({url for urls in outstanding.values() for url in urls})
        self.assertEqual(set(rows), set.union(*assignments))
        self.assertEqual(len(rows), sum(map(len, assignments)))

    def test_common_crawl_sources(self):
        from common_archive import load_common_archive

        with TemporaryDirectory() as folder:
            common = load_common_archive(ROOT, Path(folder))
            report = json.loads((self.root / "recovery.json").read_text())
            self.assertEqual(len(common), report["common_crawl_records"])
            self.assertEqual(report["common_crawl_collections"], 130)
            self.assertEqual(report["common_crawl_pending"] + len(common), 2366)
            self.assertEqual(
                report["common_crawl_leading_crlf"],
                sum(m["leading_crlf"] for m, _ in common.values()),
            )
            self.assertEqual(report["public_page_captures"], 277)
            self.assertTrue(
                {"20100209002234", "20120128011605", "20120520055624"}.issubset(
                    {m["capture_utc"] for m, _ in common.values()}
                )
            )
            for meta, src in common.values():
                self.assertEqual(digest(src.read_bytes()), meta["cdx_sha1"])
                self.assertTrue((self.public / meta["file"]).is_file())
                self.assertIn("#bytes=", meta["url"])

    def test_gif_reconstructions(self):
        report = json.loads((self.root / "recovery.json").read_text())
        originals = {
            m["url"]: m
            for path in (
                "archive/history.json",
                "supplement/additional.json",
                "supplement/round5.json",
            )
            for m in json.loads((ROOT / path).read_text())
        }
        self.assertEqual(len(report["verified_gifs"]), 16)
        for expected, item in report["verified_gifs"].items():
            data = (self.public / item["file"]).read_bytes()
            self.assertEqual(digest(data), expected)
            self.assertEqual(sha256(data).hexdigest(), item["sha256"])
            for source in item["sources"]:
                original = originals[source]
                raw = (self.public / original["file"]).read_bytes()
                self.assertEqual(sha256(raw).hexdigest(), original["sha256"])
                self.assertEqual(raw + b"\n", data)

    def test_dated_editions(self):
        report = json.loads((self.root / "recovery.json").read_text())
        self.assertEqual(len(report["banner_bitmaps"]), 2)
        for bitmap in report["banner_bitmaps"]:
            data = (self.public / bitmap["file"]).read_bytes()
            self.assertEqual(sha256(data).hexdigest(), bitmap["sha256"])
            with Image.open(BytesIO(data)) as image:
                self.assertEqual(image.format, "JPEG")
                self.assertEqual(image.size, (250, 250))
                image.load()
        self.assertFalse(any(self.public.rglob("*.swf")))
        self.assertFalse(any((self.public / "_history").glob("*.bin")))
        latest = json.loads((ROOT / "supplement/round2.json").read_text())
        snapshot = next(m["file"] for m in latest if m["original_url"].endswith("/l031223.htm"))
        old = (self.public / snapshot).read_bytes()
        live = (self.public / "l031223.htm").read_bytes()
        self.assertIn("天使たちのメロディー（バンドバージョン）", old.decode(charset(old)))
        self.assertIn("1stMaxiバージョン", live.decode(charset(live)))
        self.assertIn(snapshot.encode(), live)
        self.assertIn(b'href="../l031223.htm"', old)

    def test_directory_evidence(self):
        report = json.loads((self.root / "recovery.json").read_text())
        js = (self.public / "_assets/listings.js").read_text()
        directory = json.loads(js.removeprefix("window.centuryListings=").removesuffix(";\n"))
        posts = json.loads(
            (self.public / "_assets/posts.js").read_text().split("=", 1)[1].removesuffix(";\n")
        )
        self.assertEqual(sum(p[11] for p in posts), report["round2_new_posts"])
        self.assertEqual(sum(p[12] for p in posts), report["round3_new_posts"])
        self.assertEqual(sum(p[14] for p in posts), report["round5_new_posts"])
        self.assertEqual(sum(p[15] for p in posts), report["round6_new_posts"])
        self.assertEqual(
            len(posts)
            - report["round3_new_posts"]
            - report["round5_new_posts"]
            - report["round6_new_posts"],
            6263,
        )
        self.assertEqual(
            len(posts)
            - report["round2_new_posts"]
            - report["round3_new_posts"]
            - report["round5_new_posts"]
            - report["round6_new_posts"],
            6225,
        )
        self.assertTrue(any(p[0] == "ai" and p[1] == 5760 and p[11] for p in posts))
        self.assertEqual(report["directory_only"], len(directory))
        self.assertEqual(
            report["directory_topics"], sum(r["number"] == r["thread"] for r in directory)
        )
        existing = {(p[0], p[1]) for p in posts}
        self.assertTrue(
            any(
                r["board"] == "qa" and r["number"] == 1 and r["title"] == "天使達のメロディー"
                for r in directory
            )
        )
        for entry in directory:
            ident = (entry["board"], entry["number"])
            self.assertNotIn(ident, existing)
            existing.add(ident)
            data = (self.public / entry["source"]).read_bytes()
            self.assertEqual(data.count(f'id="listing-{entry["number"]}"'.encode()), 1)
            self.assertTrue(entry["title"])
            self.assertNotIn("body", entry)
            self.assertNotIn("\ufffd", entry["title"])

    def test_title_and_reference_evidence(self):
        evidence = json.loads((self.root / "forum-evidence.json").read_text())
        stats = json.loads((self.root / "recovery.json").read_text())
        rows = evidence["topics"]
        self.assertEqual(stats["compact_appearances"], len(rows))
        self.assertEqual(stats["compact_topics"], len({(r["board"], r["number"]) for r in rows}))
        self.assertEqual(stats["compact_topics"], 163)
        self.assertEqual(
            stats["directory_only"], stats["directory_visible"] + stats["compact_suspected_ads"]
        )
        self.assertEqual(stats["directory_visible"], 412)
        self.assertEqual({r["reply_count"] for r in rows if r["number"] == 3165}, {3, 4})
        self.assertEqual(
            {r["title"] for r in rows if r["number"] == 13643},
            {"Miスレッド", "Ｍｉ（エムアイ）スレッド"},
        )
        for r in rows:
            raw = (self.public / r["source"]).read_bytes()
            self.assertEqual(raw.count(f'id="listing-{r["number"]}"'.encode()), 1)
        self.assertEqual(
            stats["references_by_kind"], dict(deleted=20, mention=4, moved=1, mobile=13, query=2)
        )
        self.assertEqual(stats["posts_with_revisions"], 5)
        self.assertEqual(len(evidence["revisions"]), 5)
        for key, versions in evidence["revisions"].items():
            n = key.split("/")[1]
            for row in versions:
                self.assertTrue(row["body"])
                self.assertEqual(
                    (self.public / row["source"]).read_bytes().count(f'id="post-{n}"'.encode()), 1
                )
        refs = evidence["references"]
        self.assertEqual(len(refs), stats["references_only"])
        self.assertEqual(len(refs), len({r["number"] for r in refs}))
        self.assertEqual(refs[0]["number"], 4680)
        self.assertIn("3月21日の無料ライブ情報", refs[0]["excerpt"])
        self.assertNotIn("[ID:", refs[0]["excerpt"])
        query = [r for r in refs if r["kind"] == "query"]
        self.assertEqual({r["number"] for r in query}, {5394, 5411})
        records = index()
        for r in query:
            self.assertEqual(r["thread"], 5392)
            self.assertIn("&IN=" + str(r["number"]), r["href"])
            self.assertIn(f"https://web.archive.org/web/{r['stamp']}id_/{r['href']}", records)
            self.assertNotIn("body", r)
        for r in refs:
            self.assertEqual(
                (self.public / r["source"]).read_bytes().count(f'id="{r["anchor"]}"'.encode()), 1
            )

    def test_compact_queries(self):
        batch = json.loads((ROOT / "supplement/compact-availability.json").read_text())
        early = json.loads((ROOT / "supplement/early-availability.json").read_text())
        rows = json.loads((self.root / "forum-evidence.json").read_text())["topics"]
        self.assertEqual(len({e["number"] for e in batch["topics"]}), 126)
        for e in batch["topics"]:
            record = next(
                t for t in rows if t["source"] == e["listing"] and t["number"] == e["number"]
            )
            self.assertEqual(e["address"], urljoin(e["source"].split("id_/", 1)[1], record["href"]))
            for field in ("title", "stamp", "reply_count"):
                self.assertEqual(e[field], record[field])
        # The API can return an HTTP 200 and an empty dictionary on timeout.
        # Keep the first answer as well as each dated follow-up.
        repeats = {e["address"]: e for e in batch["rechecks"]}
        for entry in batch["topics"] + early["topics"]:
            if "error" in entry["result"]:
                retry = repeats.pop(entry["address"])
                self.assertEqual(retry["stamp"], entry["stamp"])
                self.assertGreater(retry["checked"], entry["checked"])
                entry = retry
            self.assertEqual(
                entry["result"],
                dict(url=entry["address"], timestamp=entry["stamp"], archived_snapshots={}),
            )
        self.assertFalse(repeats)

    def test_unarchived_forum_links(self):
        batch = json.loads((ROOT / "supplement/forum-availability.json").read_text())
        pages = json.loads(
            (self.public / "_assets/catalogue.js").read_text().split("=", 1)[1].removesuffix(";\n")
        )
        catalogue = {r[2]: r for r in pages if r[1]}
        checked = {}
        self.assertEqual(len(batch["topics"]), 328)
        self.assertEqual(len({(r["board"], r["number"]) for r in batch["topics"]}), 271)
        for e in batch["topics"] + batch["rechecks"]:
            address = e["address"]
            r = catalogue[e["listing"]]
            self.assertEqual(r[1], e["stamp"])
            self.assertEqual(e["source"], f"https://web.archive.org/web/{r[1]}id_/{r[4]}")
            scope = "refs" if e["kind"] == "ref" else "listing"
            self.assertEqual(
                self.routes["captures"][request_key(address)],
                f"/forum.html#board={e['board']}&scope={scope}&q=%23{e['number']}",
            )
            if address in checked:
                prev = checked[address]
                self.assertEqual(prev["result"]["error"]["code"], "timeout")
                self.assertGreater(e["checked"], prev["checked"])
                self.assertEqual(e["stamp"], prev["stamp"])
            self.assertEqual(e["result"]["url"], address)
            self.assertEqual(e["result"]["timestamp"], e["stamp"])
            checked[address] = e
        self.assertEqual(len(checked), 328)
        for item in checked.values():
            self.assertEqual(
                item["result"],
                dict(url=item["address"], timestamp=item["stamp"], archived_snapshots={}),
            )

    def test_reference_navigation(self):
        with serve(self.root) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page(viewport={"width": 390, "height": 830}, locale="ja-JP")
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
            page.goto(base + "forum.html#scope=versions&q=%2311689")
            self.assertIn("4月8日", page.locator("article > .body").inner_text())
            self.assertIn("来週", page.locator("article details .body").inner_text())
            page.locator("article details .body + a").click()
            page.locator("#post-11689").wait_for(state="attached")
            page.goto(base + "forum.html#scope=compact")
            self.assertIn("131", page.locator("#report").inner_text())
            page.locator("#q").fill("Miスレッド")
            self.assertIn("Ｍｉ（エムアイ）スレッド", page.locator("h2").inner_text())
            self.assertTrue(page.locator("details a").first.is_visible())
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            page.locator("details a").first.click()
            page.locator("#listing-13643").wait_for(state="attached")
            page.locator("#listing-13643 + a").click()
            self.assertIn("Ｍｉ（エムアイ）スレッド", page.locator("h2").inner_text())
            page.goto(base + "forum.html#board=ai&q=%234680")
            page.get_by_text("查看 #4680 的编号线索").click()
            page.locator('a[href$="#post-4685"]').wait_for()
            self.assertIn("3月21日の無料ライブ情報", page.locator("article .body").inner_text())
            page.locator('a[href$="#post-4685"]').click()
            page.locator("#post-4685").wait_for(state="attached")
            page.goto(base + "forum.html#scope=refs&q=%237315")
            page.locator('a[href$="#ref-7315"]').click()
            page.locator("#ref-7315").wait_for(state="attached")
            page.locator("a:has(#ref-7315)").click()
            self.assertIn("7315", page.locator("article").inner_text())
            page.goto(base + "forum.html#scope=refs&q=%239639")
            self.assertIn("原站删除公告", page.locator("article").inner_text())
            self.assertEqual(page.locator("article .body").count(), 0)
            self.assertEqual(errors, [])
            browser.close()

    def test_public_rankings(self):
        captures = json.loads((ROOT / "supplement/round2.json").read_text())
        ranks = [m for m in captures if m["original_url"].endswith("?mode=ran&no=0")]
        self.assertEqual(len(ranks), 9)
        for entry in ranks:
            page = (self.public / entry["file"]).read_bytes()
            self.assertIn(b"mode%3Dran", page)
            self.assertIn("発言ランク", page.decode(charset(page)))
        menu = (self.public / "bbs/index.html").read_bytes()
        desktop = self.routes["captures"]["/bbs/index.cgi?mode=ran&no=0"]
        # The 2006 entrance links to the closest preserved ranking.
        # The bare CGI route independently resolves to its latest snapshot.
        self.assertTrue(
            any(
                ("../" + m["file"]).encode() in menu
                for m in ranks
                if "/bbs/index.cgi" in m["original_url"]
            )
        )
        self.assertIn(
            "発言ランク",
            (self.public / desktop.lstrip("/")).read_bytes().decode("cp932", "replace"),
        )
        self.assertIn("/bbs/ibbsk.cgi?mode=ran&no=0", self.routes["captures"])

    def test_forum_index(self):
        js = (self.public / "_assets/posts.js").read_text()
        posts = json.loads(js.removeprefix("window.centuryPosts=").removesuffix(";\n"))
        report = json.loads((self.root / "recovery.json").read_text())
        self.assertEqual(len(posts), report["posts_total"])
        self.assertEqual(sum(p[13] for p in posts), report["suspected_ads"])
        self.assertEqual(len(posts) - report["suspected_ads"], report["visible_posts"])
        self.assertEqual(sum(p[12] and not p[13] for p in posts), report["round3_discussion_posts"])
        self.assertGreaterEqual(report["visible_by_board"]["early"], 325)
        self.assertTrue(any(p[0] == "early" and p[1] == 567 and not p[13] for p in posts))
        self.assertGreater(report["new_posts"], 700)
        self.assertEqual(sum(not p[9] for p in posts), 5470)
        self.assertEqual(len({(p[0], p[1]) for p in posts}), len(posts))
        self.assertEqual(sum(p[0] == "ai" and p[2] == 1 for p in posts), 13)
        snapshots = {}
        for _, number, _, _, _, _, body, path, _, _, count, *_ in posts:
            self.assertTrue(body.strip())
            self.assertNotIn("\ufffd", body)
            self.assertGreater(count, 0)
            if path not in snapshots:
                snapshots[path] = (self.public / path).read_bytes()
            self.assertEqual(snapshots[path].count(f'id="post-{number}"'.encode()), 1)

    def test_sources_of_posts(self):
        def asset(name):
            js = (self.public / "_assets" / (name + ".js")).read_text()
            return json.loads(js.split("=", 1)[1].removesuffix(";\n"))

        sources = asset("appearances")
        records = {r[2]: r for r in asset("catalogue") if r[1]}
        stats = json.loads((self.root / "recovery.json").read_text())
        pages = sources["pages"]
        self.assertEqual(len(pages), stats["post_source_pages"])
        self.assertEqual(len(pages), len({p[0] for p in pages}))
        self.assertEqual(len(sources["posts"]), stats["posts_total"])
        html_by_id = {}
        for i, (file, stamp, kind, common) in enumerate(pages):
            record = records[file]
            self.assertEqual(stamp, record[1])
            self.assertEqual(common, record[6] == "new-common")
            self.assertTrue(record[6] == "v0" or record[6].startswith("new"), file)
            if kind == "quote":
                self.assertIn("&IN=", record[4])
            html_by_id[i] = (self.public / file).read_bytes()
        total = multi = days = 0
        for p in asset("posts"):
            refs = sources["posts"][p[0] + "/" + str(p[1])]
            self.assertEqual(len(refs), p[10])
            self.assertEqual(refs, sorted(set(refs)))
            self.assertIn([p[7], p[8]], [pages[i][:2] for i in refs])
            total += len(refs)
            multi += len(refs) > 1
            days += len({pages[i][1][:8] for i in refs}) > 1
            for i in refs:
                self.assertEqual(html_by_id[i].count(f'id="post-{p[1]}"'.encode()), 1, pages[i])
        self.assertEqual(total, stats["post_occurrences"])
        self.assertEqual(multi, stats["posts_on_multiple_pages"])
        self.assertEqual(days, stats["posts_on_multiple_dates"])

    def test_dated_forum_navigation(self):
        from resume_wayback import request_forms

        rows = json.loads((ROOT / "supplement/round6.json").read_text())
        empty = next(m for m in rows if m["capture_utc"] == "20040520062839")
        self.assertIn(empty["requested_url"], request_forms(empty["url"], index()[empty["url"]]))
        with serve(self.root) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page(viewport={"width": 390, "height": 830}, locale="ja-JP")
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
            page.goto(base + "forum.html#board=ai&q=%238159")
            page.locator(".appearances summary").click()
            page.locator(".appearances li").first.wait_for()
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            target = page.locator('.appearances a[href*="20050330094843-"]')
            self.assertIn("2005-03-30 09:48:43", target.inner_text())
            target.click()
            page.locator("#post-8159").wait_for(state="attached")
            page.goto(base + empty["file"])
            self.assertEqual(page.locator('[id^="post-"]').count(), 0)
            self.assertEqual(page.locator("input:enabled,textarea:enabled").count(), 0)
            page.get_by_text("引用対象 #5672", exact=True).click()
            self.assertIn("#5672", page.locator("article .meta").inner_text())
            page.goto(base + "forum.html#scope=refs&q=%235394")
            self.assertIn("IN=5394", page.locator("article").inner_text())
            page.get_by_text("表单快照", exact=True).click()
            page.locator("#ref-5394").wait_for()
            page.get_by_text("目録 #5392", exact=True).click()
            self.assertEqual(page.locator("article h2").inner_text(), "１年前")
            self.assertEqual(errors, [])
            browser.close()

    def test_forum_navigation(self):
        report = json.loads((self.root / "recovery.json").read_text())
        with serve(self.root) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page(viewport={"width": 390, "height": 830}, locale="ja-JP")
            page.set_default_timeout(6000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
            page.goto(base + "archive.html#view=added")
            self.assertIn(
                str(report["new_responses"] + report["common_crawl_records"]),
                page.locator("#report").inner_text(),
            )
            page.locator("#latest").click()
            self.assertIn(str(report["round6_responses"]), page.locator("#report").inner_text())
            page.get_by_text("第五轮快照", exact=True).click()
            page.locator("#report", has_text=f"共 {report['round5_responses']} 条记录").wait_for()
            self.assertIn(
                str(report["round5_responses"]),
                page.locator("#report").inner_text(),
            )
            self.assertTrue(page.locator("#highlights").is_visible())
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            page.locator("#verifiedDates").click()
            self.assertIn(str(report["verified_dates"]), page.locator("#report").inner_text())
            self.assertGreater(page.locator("#results li").count(), 0)
            page.get_by_text("Common Crawl 存档", exact=True).click()
            page.locator(
                "#report", has_text=f"共 {report['common_crawl_records']} 条记录"
            ).wait_for()
            page.locator("#pictures").click()
            page.locator(".thumb").first.wait_for()
            self.assertTrue(page.locator(".thumb").first.evaluate("i=>i.naturalWidth>0"))
            page.get_by_text("论坛全文检索", exact=True).click()
            page.locator("article").first.wait_for()
            page.locator("#scope").select_option("latest")
            self.assertIn(
                str(
                    report["round6_discussion_posts"]
                    or report["round5_discussion_posts"]
                    or report["round3_discussion_posts"]
                ),
                page.locator("#report").inner_text(),
            )
            page.locator("#scope").select_option("listing")
            self.assertIn(str(report["directory_visible"]), page.locator("#report").inner_text())
            self.assertTrue(page.locator("#year").is_hidden())
            page.locator('[data-board="qa"]').click()
            page.locator("#q").fill("#1")
            self.assertEqual(page.locator("h2").inner_text(), "天使達のメロディー")
            page.locator('a[href$="#listing-1"]').click()
            page.locator("#listing-1").wait_for(state="attached")
            page.goto(base + "forum.html")
            page.locator("#scope").select_option("ads")
            self.assertIn(str(report["suspected_ads"]), page.locator("#report").inner_text())
            page.locator("#scope").select_option("new")
            self.assertIn(str(report["visible_new_posts"]), page.locator("#report").inner_text())
            page.locator('[data-board="ai"]').click()
            page.locator("#q").fill("#1")
            self.assertEqual(page.locator("article").count(), 1)
            page.get_by_text("同一讨论串 #1", exact=True).click()
            page.locator("#focus").wait_for()
            self.assertEqual(page.locator("article").count(), 13)
            self.assertEqual(page.locator("h2").first.inner_text(), "新BBSです")
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            page.locator('a[href$="#post-1"]').first.click()
            page.locator("#post-1").wait_for(state="attached")
            self.assertIn("とりあえず使ってみてください", page.locator("body").inner_text())
            page.goto(base + "bbs/index.cgi?mode=res&namber=46&page=40&RES=1-3&H=tp&no=1")
            page.locator('a[href$="#listing-46"]').wait_for()
            self.assertEqual(page.locator("h2").inner_text(), "松山ツアー")
            self.assertEqual(page.locator("article .body").count(), 0)
            page.goto(base + "bbs/index.cgi?no=1")
            self.assertIn("先取りBBS", page.locator("body").inner_text())
            page.locator('a[href$="board=early&topic=24"]').first.click()
            page.locator("#focus").wait_for()
            self.assertIn("On The Street", page.locator("article").first.inner_text())
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            page.goto(base + "forum.html#board=qa&q=ツバサニュース")
            self.assertIn("ツバサニュース", page.locator("article").first.inner_text())
            self.assertEqual(errors, [])
            browser.close()

    def test_local_navigation(self):
        for f in self.public.rglob("*.htm*"):
            raw = f.read_bytes()
            if not raw.strip():
                continue
            doc = html.fromstring(raw.decode(charset(raw), "replace"))
            for el, attr, value, _ in doc.iterlinks():
                if attr == "codebase" or value.startswith(
                    ("data:", "about:", "#", "mailto:", "javascript:")
                ):
                    continue
                url = urlsplit(value)
                if url.scheme or url.netloc:
                    self.assertIn(el.tag, ("a", "area"), (f, value))
                    self.assertNotIn(url.hostname, ("century.st", "www.century.st"), (f, value))
                elif url.path:
                    dest = (f.parent / url.path).resolve()
                    self.assertTrue(dest.is_relative_to(self.public) and dest.is_file(), (f, value))
                    self.assertNotIn("_status", dest.parts, (f, value))

    def test_topic_menus(self):
        report = json.loads((self.root / "recovery.json").read_text())
        rows = json.loads((self.root / "forum-menus.json").read_text())
        self.assertEqual(len(rows), report["topic_menu_rows"])
        self.assertGreaterEqual(report["topics_with_menus"], 610)
        self.assertEqual(report["full_directory_titles"], 4)
        self.assertGreaterEqual(report["topic_menu_links"], 2400)
        pages = {}
        for r in rows:
            if r["source"] not in pages:
                pages[r["source"]] = (self.public / r["source"]).read_bytes()
            self.assertEqual(pages[r["source"]].count(f'id="{r["anchor"]}"'.encode()), 1)
            self.assertNotIn("\ufffd", r["title"])
        self.assertIn("ゆっきースレッド", [r["title"] for r in rows if r["number"] == 13211])
        self.assertEqual({r["board"] for r in rows}, {"qa", "early", "ai"})
        for url, end in [
            ("/bbs/index.cgi?mode=res&namber=13211&no=0", "board=ai&topic=13211"),
            ("/bbs/ibkt.cgi?mode=al2&nam=17012&no=0", "board=ai&scope=listing&q=%2317012"),
        ]:
            self.assertEqual(self.routes["captures"][url], "/forum.html#" + end)

    def test_topic_menu_navigation(self):
        with serve(self.root) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page(viewport={"width": 390, "height": 840}, locale="ja-JP")
            page.set_default_timeout(5500)
            page.goto(base + "forum.html#scope=topics&q=%238159")
            self.assertEqual(page.locator("h2").inner_text(), "AIMANIA更新")
            self.assertTrue(page.locator(".menu-history p").first.is_visible())
            self.assertIn("313 条回复", page.locator(".menu-history p").first.inner_text())
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            page.locator(".menu-history a").first.click()
            page.locator("#entry-8159").wait_for(state="attached")
            page.goto(base + "forum.html#scope=topics&q=ゆっきースレッド")
            self.assertEqual(page.locator("h2").inner_text(), "ゆっきー（中島有紀）スレッド")
            self.assertIn("ゆっきースレッド", page.locator(".menu-history").inner_text())
            page.goto(base + "bbs/index.cgi?namber=17012&mode=res&no=0")
            self.assertIn("長田（神戸）", page.locator("h2").inner_text())
            page.get_by_text("完整标题出处", exact=False).click()
            page.locator("#entry-17012").wait_for(state="attached")
            page.goto(base + "bbs/")
            page.locator('a[href$="board=ai&topic=13211"]').first.click()
            page.locator("#focus").wait_for()
            self.assertIn("中島有紀", page.locator("h2").first.inner_text())
            browser.close()

    def test_linked_images(self):
        js = (self.public / "_assets/linked-images.js").read_text()
        images = json.loads(js.split("=", 1)[1].removesuffix(";\n"))
        rows = json.loads((ROOT / "supplement/linked-images.json").read_text())
        live = {r["url"]: r for r in rows if r["status"] == 200}
        self.assertEqual(len(live), 6)
        self.assertEqual({r[4] for r in images}, set(live))
        for group, _, file, _, url, _, _, _, referrer in images:
            m = live[url]
            data = (self.public / file).read_bytes()
            self.assertEqual(sha256(data).hexdigest(), m["sha256"])
            with Image.open(BytesIO(data)) as im:
                im.load()
                self.assertEqual(list(im.size), m["dimensions"])
            page = (self.public / referrer).read_bytes()
            if group == "论坛":
                history = json.loads((ROOT / "supplement/round6.json").read_text())
                banner = next(
                    x for x in history if x["original_url"] == url.replace("https:", "http:")
                )
                self.assertEqual((self.public / banner["file"]).read_bytes(), data)
                tag = Path(banner["file"]).name.encode()
                self.assertEqual(
                    sum(tag in f.read_bytes() for f in (self.public / "_history").glob("*.html")),
                    515,
                )
                self.assertIn(tag, page)
            else:
                self.assertIn(("../" + file).encode(), page)
        self.assertEqual(
            sum(
                b"../i/index.htm" in f.read_bytes()
                for f in (self.public / "_history").glob("*.html")
            ),
            12,
        )

    def test_illustration_navigation(self):
        with serve(self.root) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page(viewport={"width": 390, "height": 830}, locale="ja-JP")
            errors = []
            page.set_default_timeout(5000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on(
                "response",
                lambda r: (
                    errors.append(r.url) if r.status >= 400 or not r.url.startswith(base) else None
                ),
            )
            page.goto(base + "archive.html#view=linked")
            self.assertEqual(page.locator(".thumb").count(), 6)
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            page.get_by_text("查看引用页", exact=True).nth(2).click()
            page.wait_for_function(
                "Array.from(document.images).filter(i=>i.naturalWidth>0).length===3"
            )
            page.goto(base + "dictionary.html#q=%2325")
            page.wait_for_function(
                "Array.from(document.querySelectorAll('.drawings img')).filter(i=>i.naturalWidth>0).length===2"
            )
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            page.get_by_text("打开这份原页", exact=True).click()
            self.assertEqual(page.locator('a[href^="../img/"]').count(), 2)
            self.assertEqual(errors, [])
            browser.close()

    def test_archived_reading_links(self):
        stats = json.loads((self.root / "recovery.json").read_text())
        counts = stats["forum_navigation_by_kind"]
        self.assertEqual(stats["forum_navigation_links"], sum(counts.values()))
        self.assertEqual(counts["landing_ranges"], 50)
        self.assertGreater(counts["list"], 500)
        self.assertGreater(counts["mobile_post"], 80)
        self.assertGreater(counts["thread"], 900)
        with serve(self.root) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page(viewport={"width": 390, "height": 830}, locale="ja-JP")
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
            page.goto(base + "_history/20050330094930-e33bbf3f14d2.html")
            page.get_by_text("＜一覧表示に戻る", exact=True).first.click()
            page.wait_for_url(base + "bbs/index.html")
            page.get_by_text("1-18", exact=True).first.click()
            page.locator("#focus").wait_for()
            self.assertIn("18558", page.locator("#focus").inner_text())
            page.goto(base + "_history/20041124183926-b4b2fe5d367b.html")
            page.get_by_text("次の親>", exact=True).first.click()
            self.assertIn("#9993", page.locator("article .meta").inner_text())
            page.goto(base + "_history/20050331081319-01caae1af442.html")
            page.get_by_text("トピック表示", exact=True).first.click()
            page.locator("article").first.wait_for()
            self.assertEqual(page.locator("#scope").input_value(), "topics")
            self.assertEqual(errors, [])
            browser.close()

    def test_dictionary_sources(self):
        report = json.loads((self.root / "recovery.json").read_text())
        dic = json.loads((self.root / "dictionary.json").read_text())
        self.assertTrue(all(row["stamp"] < "20070427000000" for row in dic["sources"].values()))
        self.assertEqual(report["dictionary_dates"], len(dic["sources"]))
        self.assertEqual(
            report["dictionary_words"], sum(bool(e["versions"]) for e in dic["entries"])
        )
        self.assertEqual(
            report["dictionary_versions"], sum(len(e["versions"]) for e in dic["entries"])
        )
        self.assertEqual(self.routes["captures"]["/dic/"], "/restricted.html")
        rows = {e["number"]: e for e in dic["entries"]}
        self.assertEqual(report["dictionary_words"], 204)
        self.assertEqual(report["dictionary_versions"], 212)
        self.assertEqual(report["dictionary_index_only"], 1)
        self.assertEqual(report["dictionary_menu_variants"], 28)
        self.assertEqual(rows[1]["versions"][0]["reading"], "かわしまあい")
        self.assertEqual(rows[213]["menu"]["name"], "あいす")
        self.assertEqual(rows[213]["versions"], [])
        self.assertEqual(rows[213]["menu"]["updated"], "2005/1/13,20:52")
        self.assertEqual(rows[213]["menu"]["category"], "人物")
        self.assertIn("ただ若く", str(rows[20]["versions"][0]["sections"]))
        self.assertNotIn("\ufffd", str(rows))
        for key, entry in rows.items():
            for menu in [entry["menu"], *entry["older_menus"]]:
                page = (self.public / menu["source"]).read_bytes()
                self.assertEqual(page.count(f'id="term-{key}"'.encode()), 1)
            for row in entry["versions"]:
                info = dic["sources"][row["source"]]
                self.assertEqual(info["stamp"], row["stamp"])
                self.assertTrue(info["address"].endswith("data=" + str(key)))
                raw = (self.public / row["source"]).read_bytes()
                self.assertEqual(charset(raw), "euc_jp")
                self.assertEqual(raw.decode("euc_jis_2004", "replace").count("\ufffd"), 0)

    def test_dictionary_navigation(self):
        with serve(self.root) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page(viewport={"width": 390, "height": 849}, locale="ja-JP")
            page.set_default_timeout(5500)
            errors = []
            page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + "dictionary.html#q=%2320")
            self.assertIn("ただ若く", page.locator("article").inner_text())
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            page.locator("#q").fill("かわしまあい")
            self.assertTrue(
                page.get_by_role("link", name="川嶋あい", exact=True).first.is_visible()
            )
            page.locator("#q").fill("#213")
            self.assertIn("仅存目录", page.locator("article").inner_text())
            page.set_viewport_size({"width": 1130, "height": 820})
            page.get_by_text("日文原版", exact=False).click()
            page.wait_for_url(base + "2004/dic/index.html")
            page.wait_for_load_state("load")
            left = page.frame(name="index")
            right = page.frame(name="view")
            left.get_by_text("全表示", exact=True).click()
            left.get_by_role("link", name="川嶋あい", exact=True).click()
            right.get_by_text("項目名", exact=True).first.wait_for()
            self.assertIn("かわしまあい", right.locator("table").first.inner_text())
            self.assertEqual(right.evaluate("document.characterSet"), "EUC-JP")
            self.assertTrue(
                right.evaluate('getComputedStyle(document.body).backgroundImage.includes(".gif")')
            )
            self.assertEqual(len(page.context.pages), 1)
            self.assertEqual(errors, [])
            browser.close()

    def test_interactive_site(self):
        with serve(self.root) as base, sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=shutil.which("chromium"))
            context = b.new_context(
                viewport={"width": 1280, "height": 960},
                locale="ja-JP",
                timezone_id="Asia/Tokyo",
                service_workers="block",
            )
            issues = []

            def block(route):
                if route.request.url.startswith(base):
                    route.continue_()
                else:
                    issues.append(route.request.url)
                    route.abort()

            context.route("**/*", block)
            page = context.new_page()
            page.on("pageerror", lambda e: issues.append(str(e)))
            page.on("response", lambda r: issues.append(r.url) if r.status >= 400 else None)
            page.set_default_timeout(8000)
            page.goto(base + "index.shtml")
            page.wait_for_timeout(650)
            self.assertEqual(
                sha256(page.screenshot(animations="disabled")).digest(),
                sha256((ROOT / "evidence/original/home.png").read_bytes()).digest(),
            )
            nav = page.frame_locator("frame[name=b]")
            body = page.frame_locator("frame[name=a]")
            for item, expected in (
                ("☆aibbs☆", "2006年5月26日"),
                ("※注意事項※", "aibbsをみんなで楽しく使うための注意事項です"),
                ("☆先取りBBS☆", "先取りBBSの投稿を読む"),
                ("☆Q&A掲示板☆", "2004年12月5日"),
            ):
                nav.get_by_text("BBS", exact=True).click()
                body.get_by_text(item, exact=True).click()
                body.get_by_text(expected).first.wait_for()
                self.assertEqual(body.locator("input:enabled,textarea:enabled").count(), 0)
            self.assertEqual(body.locator('a[href*="#topic-"]').count(), 20)
            body.get_by_text("ツバサニュース", exact=True).click()
            body.locator("#topic-475").wait_for()
            self.assertTrue(page.frame(name="a").url.endswith("#topic-475"))
            self.assertIn("ツバサニュースはどの様に", body.locator("body").inner_text())
            nav.get_by_text("CHAT", exact=True).click()
            rooms = body.frame_locator("frame[name=rooms]")
            menu = body.frame_locator("frame[name=menu]")
            rooms.get_by_text("入室する前に少しだけ").first.wait_for()
            menu.get_by_text("CHAT講座", exact=True).click()
            rooms.get_by_text("チャットってなあに？").first.wait_for()
            menu.get_by_text("1.カワシマニア", exact=True).click()
            rooms.get_by_text("保存版では入室できません").first.wait_for()
            menu.get_by_text("2004年のチャット記録").click()
            body.frame_locator("frame[name=down]").get_by_text(
                "参加者", exact=False
            ).first.wait_for()
            nav.get_by_text("AIMANIA", exact=True).click()
            left = body.frame_locator("frame[name=aimaniamenu]")
            right = body.frame_locator("frame[name=aimaniab]")
            left.get_by_text("LIVEMANIA", exact=True).click()
            left.locator('a[href="l230909.htm"]').click()
            right.get_by_text("ベトナムフェスタ").first.wait_for()
            page.goto(base + "s01304.htm")
            page.get_by_text("収録アルバムの曲目を見る").click()
            self.assertEqual(page.locator("#track-s01304").inner_text(), "僕たちは...")
            page.goto(base + "fc/join/form2.shtml")
            self.assertEqual(
                page.locator("input:enabled,textarea:enabled,select:enabled").count(), 0
            )
            page.goto(base + "i/index.htm")
            self.assertTrue(page.locator('img[width="120"]').evaluate("i=>i.naturalWidth===120"))
            page.goto(base + "2003/")
            self.assertIn("一周年", body.locator("body").inner_text())
            self.assertEqual(issues, [])
            b.close()


if __name__ == "__main__":
    unittest.main()

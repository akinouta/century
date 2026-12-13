"""Integration tests against a fresh restoration, independent of the offline mirror."""

import json
import shutil
import unittest
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import httpx
from lxml import html
from PIL import Image
from playwright.sync_api import sync_playwright

from collect import HOME, charset
from rebuild_web import ROOT, check_sources, rebuild
from wayback import digest
from web_server import serve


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
        self.assertEqual(sum(map(len, links.values())), 357)

    def test_extended_sources(self):
        report = json.loads((self.root / "recovery.json").read_text())
        responses = json.loads((ROOT / "supplement/additional.json").read_text())
        latest = json.loads((ROOT / "supplement/round2.json").read_text())
        self.assertEqual(len(latest), report["round2_responses"])
        self.assertTrue(all(m["received_sha1_base32"] == m["cdx_sha1"] for m in latest))
        responses.extend(latest)
        received = {m["url"] for m in responses}
        old = {m["url"] for m in json.loads((ROOT / "archive/history.json").read_text())}
        inferred = json.loads((self.root / "quotation-sources.json").read_text())
        reused = json.loads((self.root / "identical-sources.json").read_text())
        pending = json.loads((self.root / "unmatched.json").read_text())
        self.assertTrue(old.isdisjoint(received))
        self.assertTrue((old | received).isdisjoint(inferred))
        self.assertTrue((old | received | inferred.keys()).isdisjoint(reused))
        self.assertEqual(report["new_responses"], len(received))
        self.assertEqual(
            report["historical_entries"], len(old) + len(received) + len(inferred) + len(reused)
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

    def test_gif_reconstructions(self):
        report = json.loads((self.root / "recovery.json").read_text())
        originals = {
            m["url"]: m
            for path in ("archive/history.json", "supplement/additional.json")
            for m in json.loads((ROOT / path).read_text())
        }
        self.assertEqual(len(report["verified_gifs"]), 15)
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
        self.assertEqual(len(posts) - report["round2_new_posts"], 6225)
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
        self.assertIn((".." + desktop).encode(), menu)
        self.assertIn("/bbs/ibbsk.cgi?mode=ran&no=0", self.routes["captures"])

    def test_forum_index(self):
        js = (self.public / "_assets/posts.js").read_text()
        posts = json.loads(js.removeprefix("window.centuryPosts=").removesuffix(";\n"))
        report = json.loads((self.root / "recovery.json").read_text())
        self.assertEqual(len(posts), report["posts_total"])
        self.assertGreater(report["new_posts"], 700)
        self.assertEqual(sum(not p[9] for p in posts), 5470)
        self.assertEqual(len({(p[0], p[1]) for p in posts}), len(posts))
        self.assertEqual(sum(p[0] == "ai" and p[2] == 1 for p in posts), 13)
        snapshots = {}
        for _, number, _, _, _, _, body, path, _, _, count, _ in posts:
            self.assertTrue(body.strip())
            self.assertNotIn("\ufffd", body)
            self.assertGreater(count, 0)
            if path not in snapshots:
                snapshots[path] = (self.public / path).read_bytes()
            self.assertEqual(snapshots[path].count(f'id="post-{number}"'.encode()), 1)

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
            self.assertIn(str(report["new_responses"]), page.locator("#report").inner_text())
            page.locator("#latest").click()
            self.assertIn(str(report["round2_responses"]), page.locator("#report").inner_text())
            self.assertTrue(page.locator("#highlights").is_visible())
            self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth"))
            page.locator("#pictures").click()
            page.locator(".thumb").first.wait_for()
            self.assertTrue(page.locator(".thumb").first.evaluate("i=>i.naturalWidth>0"))
            page.get_by_text("论坛全文检索", exact=True).click()
            page.locator("article").first.wait_for()
            page.locator("#scope").select_option("latest")
            self.assertIn(str(report["round2_new_posts"]), page.locator("#report").inner_text())
            page.locator("#scope").select_option("listing")
            self.assertIn(str(report["directory_only"]), page.locator("#report").inner_text())
            self.assertTrue(page.locator("#year").is_hidden())
            page.locator('[data-board="qa"]').click()
            page.locator("#q").fill("#1")
            self.assertEqual(page.locator("h2").inner_text(), "天使達のメロディー")
            page.locator('a[href$="#listing-1"]').click()
            page.locator("#listing-1").wait_for(state="attached")
            page.goto(base + "forum.html")
            page.locator("#scope").select_option("new")
            self.assertIn(str(report["new_posts"]), page.locator("#report").inner_text())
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
                ("※注意事項※", "2004年12月5日"),
                ("☆先取りBBS☆", "保存できませんでした"),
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
            body.frame_locator("frame[name=menu]").get_by_text("2004年のチャット記録").click()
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

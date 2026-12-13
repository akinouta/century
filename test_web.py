"""Integration tests against a fresh restoration, independent of the offline mirror."""

import json
import shutil
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import httpx
from lxml import html
from playwright.sync_api import sync_playwright

from collect import HOME, charset
from rebuild_web import ROOT, check_sources, rebuild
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
        check_sources(ROOT)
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

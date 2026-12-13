"""Validate the actual Century archive, not just the recorder fixture."""

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from lxml import html
from PIL import Image
from playwright.sync_api import sync_playwright

from collect import charset
from replay import serve
from restore import extract

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"


def visible(data):
    doc = html.fromstring(data.decode(charset(data), "replace"))
    text = " ".join(doc.xpath("//body//text()[not(ancestor::script) and not(ancestor::style)]"))
    return " ".join(text.split())


class Preservation(unittest.TestCase):
    def test_all_current_responses(self):
        with TemporaryDirectory() as tmp:
            pairs = extract(ROOT / "archive", "century", Path(tmp))
            count = 0
            for meta, source in pairs.values():
                file = SITE / meta["file"]
                self.assertTrue(file.is_file(), meta["url"])
                mime = meta["headers"]["content-type"]
                if meta["status"] == 200 and mime == "text/html" and meta["size"]:
                    self.assertEqual(
                        visible(source.read_bytes()), visible(file.read_bytes()), meta["url"]
                    )
                    count += 1
                elif not mime.startswith("application/javascript"):
                    self.assertEqual(source.read_bytes(), file.read_bytes(), meta["url"])
                if mime.startswith("image/"):
                    with Image.open(file) as img:
                        img.load()
            self.assertEqual(count, 1404)

    def test_local_targets(self):
        for file in SITE.rglob("*.htm*"):
            data = file.read_bytes()
            if not data.strip():
                continue
            doc = html.fromstring(data.decode(charset(data), "replace"))
            for node, attr, val, _ in doc.iterlinks():
                if attr == "codebase" or val.startswith(
                    ("data:", "about:", "#", "mailto:", "javascript:")
                ):
                    continue
                url = urlsplit(val)
                if url.scheme or url.netloc:
                    self.assertIn(node.tag, ("a", "area"), f"{val} on {file}")
                elif url.path:
                    target = (file.parent / url.path).resolve()
                    self.assertTrue(
                        target.is_relative_to(SITE) and target.is_file(), f"{val} on {file}"
                    )

    def test_navigation(self):
        with serve(SITE) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            context = browser.new_context(
                locale="ja-JP", timezone_id="Asia/Tokyo", service_workers="block"
            )
            external = []

            def restrict(route):
                if route.request.url.startswith(base):
                    route.continue_()
                else:
                    external.append(route.request.url)
                    route.abort()

            context.route("**/*", restrict)
            tab = context.new_page()
            tab.set_default_timeout(8000)
            tab.goto(base)
            self.assertEqual(tab.title(), "川嶋あいファンサイト“Century”")
            menu = tab.frame_locator("frame[name=b]")
            top = tab.frame_locator("frame[name=a]")
            left = top.frame_locator("frame[name=aimaniamenu]")
            right = top.frame_locator("frame[name=aimaniab]")
            menu.get_by_text("AIMANIA", exact=True).click()
            left.get_by_text("LIVEMANIA", exact=True).click()
            left.locator('a[href="livemenu2002.htm"]').click()
            left.locator('a[href="l021110.htm"]').click()
            right.get_by_text("あいちゃん初のワンマンライブ", exact=False).first.wait_for()
            left.locator('a[href="livemenu.htm"]').first.click()
            left.locator('a[href="l230909.htm"]').click()
            right.get_by_text("ベトナムフェスタ", exact=False).first.wait_for()
            left.locator('a[href="aimaniamenu.htm"]').first.click()
            left.get_by_text("GOODSMANIA", exact=True).click()
            left.locator('a[href="goodsmenu03.htm"]').click()
            left.locator('a[href="g_ticket001.htm"]').click()
            self.assertGreater(
                right.locator('img[src="ticket001.jpg"]').evaluate(
                    "async i=>{await i.decode();return i.naturalWidth}"
                ),
                0,
            )
            menu.get_by_text("DISCOGRAPHY", exact=True).click()
            top.frame_locator("frame[name=discomenu]").get_by_text("SINGLE", exact=True).click()
            top.frame_locator("frame[name=discob]").get_by_text(
                "大丈夫だよ", exact=False
            ).first.wait_for()
            menu.get_by_text("TOP", exact=True).click()
            top.locator('a[href="i/index.htm"]').wait_for()
            tab.goto(base + "i/index.htm")
            tab.locator('a[href="live.htm"]').click()
            self.assertEqual(tab.url, base + "i/live.htm")
            self.assertEqual(external, [])
            browser.close()

    def test_historical_index(self):
        rows = json.loads((ROOT / "archive/history.json").read_text())
        with TemporaryDirectory() as tmp:
            self.assertEqual(len(rows), len(extract(ROOT / "archive", "history", Path(tmp))))
        self.assertTrue(all((SITE / r["file"]).is_file() for r in rows))
        with serve(SITE) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            tab = browser.new_page(viewport={"width": 390, "height": 800})
            tab.set_default_timeout(8000)
            tab.route(
                "**/*",
                lambda route: (
                    route.continue_() if route.request.url.startswith(base) else route.abort()
                ),
            )
            tab.goto(base + "archive.html")
            tab.fill("#search", "渋谷")
            self.assertGreater(tab.locator("li").count(), 0)
            self.assertLessEqual(tab.evaluate("document.documentElement.scrollWidth"), 390)
            tab.click("#past")
            tab.select_option("#section", value="历代首页")
            tab.select_option("#year", value="2003")
            tab.locator("li a").first.click()
            self.assertIn("/_history/2003", tab.url)
            self.assertIn("川嶋あい", tab.locator("body").inner_text())
            tab.go_back()
            self.assertEqual(tab.locator("#year").input_value(), "2003")
            tab.select_option("#year", value="2006")
            tab.select_option("#section", value="aibbs")
            tab.locator("li a").first.click()
            self.assertIn("aibbs", tab.title().lower())
            self.assertGreater(tab.locator("form").count(), 0)
            self.assertEqual(tab.locator("form input:enabled").count(), 0)
            tab.goto(base + "archive.html")
            tab.click("#recovered")
            self.assertEqual(tab.locator("li").count(), 21)
            tab.fill("#search", "20170820_gakuyahana")
            tab.locator("li a").click()
            self.assertGreater(tab.locator("img").evaluate("i=>i.naturalWidth"), 0)
            tab.go_back()
            self.assertEqual(tab.locator("#recovered").get_attribute("aria-pressed"), "true")
            self.assertEqual(tab.locator("li").count(), 1)
            browser.close()

    def test_2003_edition(self):
        records = json.loads((ROOT / "archive/2003.json").read_text())
        past = {r["url"]: r for r in json.loads((ROOT / "archive/history.json").read_text())}
        self.assertEqual(set(records), {"/", "/b.htm", "/indexa.shtml"})
        for entry in records.values():
            self.assertTrue(entry["index_time_utc"].startswith("200311"))
            self.assertEqual(past[entry["response"]]["received_sha1_base32"], entry["digest"])
        with serve(SITE) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            tab = browser.new_page(viewport={"width": 1280, "height": 960})
            tab.set_default_timeout(8000)
            remote = []

            def local(route):
                if route.request.url.startswith(base):
                    route.continue_()
                else:
                    remote.append(route.request.url)
                    route.abort()

            tab.route("**/*", local)
            tab.goto(base + "2003/index.html")
            main = tab.frame_locator("frame[name=a]")
            nav = tab.frame_locator("frame[name=b]")
            self.assertIn("一周年", main.locator("body").inner_text())
            self.assertTrue(
                main.locator("img").evaluate_all(
                    "els => els.length > 0 && els.every(i => i.complete && i.naturalWidth > 0)"
                )
            )
            for label, snippet in (
                ("ABOUT", "このサイトについて"),
                ("FAQ", "よくある質問と答"),
                ("PROFILE", "現役高校生シンガー"),
                ("BBS", "目的に合わせて"),
                ("FC", "渋谷公会堂ライブ"),
                ("TOP", "一周年"),
            ):
                nav.get_by_text(label, exact=True).click()
                main.get_by_text(snippet, exact=False).first.wait_for()
            self.assertEqual(remote, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()

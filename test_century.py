"""Local fixtures only. No pages or artwork from Century are included."""

import shutil
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import sync_playwright

import century


class Fixture(BaseHTTPRequestHandler):
    files = {
        "/favicon.ico": ("image/svg+xml", '<svg xmlns="http://www.w3.org/2000/svg"/>'),
        "/": (
            "text/html; charset=Shift_JIS",
            "<title>テスト</title><frameset cols='200,*'>"
            "<frame src='/menu'><frame name='main' src='/news?p=1'></frameset>",
        ),
        "/menu": (
            "text/html",
            "<a href='/news?p=2#top' target='main'>2</a>"
            "<a href='https://example.invalid/'>external</a>",
        ),
        "/news?p=1": (
            "text/html",
            "<meta charset=Shift_JIS><link rel=stylesheet href='/a.css'>"
            "<p>お知らせ</p><script src='/a.js'></script>",
        ),
        "/a.css": ("text/css", "body {background:url(bg.svg)}"),
        "/bg.svg": (
            "image/svg+xml",
            '<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9">'
            '<circle cx="4" cy="4" r="3" fill="tan"/></svg>',
        ),
        "/a.js": ("text/javascript", "document.body.append('2005')"),
        "/news?p=2": ("text/html", "<meta charset=Shift_JIS><title>二</title><p id=top>二</p>"),
        "/bad": ("text/html", "<img src=/missing><img src='https://example.invalid/not-here'>"),
    }

    def do_GET(self):
        if self.path in ("/moved", "/away"):
            self.send_response(302)
            self.send_header(
                "Location", "/" if self.path == "/moved" else "https://example.invalid/"
            )
            self.end_headers()
        elif self.path in self.files:
            mime, data = self.files[self.path]
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Set-Cookie", "test=discard")
            self.end_headers()
            self.wfile.write(data.encode("cp932"))
        else:
            self.send_error(404)

    def log_message(self, *args):
        pass


@contextmanager
def fixture():
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


class TestSnapshot(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "capture"

    def run_cli(self, *args):
        with (
            patch("sys.argv", ["century.py", args[0], str(self.root), *args[1:]]),
            patch("century.time.sleep", lambda _: None),
        ):
            return century.main()

    def test_offline(self):
        with fixture() as host:
            # Independent reference: no recorder or request interception.
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=shutil.which("chromium"))
                page = browser.new_page(
                    locale="ja-JP",
                    timezone_id="Asia/Tokyo",
                    viewport={"width": 1280, "height": 960},
                )
                page.goto(host + "/")
                self.assertIn(
                    "お知らせ2005", page.frame(name="main").locator("body").text_content()
                )
                original = page.screenshot(full_page=True, animations="disabled")
                browser.close()
            self.assertEqual(self.run_cli("capture", host + "/", "--pages", "2"), 0)
        self.assertEqual(original, (self.root / "page-0001.png").read_bytes())
        snap = century.Snapshot(self.root)
        self.assertEqual([p["title"] for p in snap.data["pages"]], ["テスト", "二"])
        self.assertEqual(
            {host + name for name in Fixture.files if name != "/bad"}, set(snap.resources)
        )
        for url in snap.resources:
            status, headers, data = snap.read(url)
            self.assertEqual(status, 200)
            self.assertNotIn("Set-Cookie", dict(headers))
            self.assertEqual(data, Fixture.files[url[len(host) :]][1].encode("cp932"))
        self.assertEqual(self.run_cli("check"), 0)
        with snap.warc.open("ab") as f:
            f.write(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            century.Snapshot(self.root)

    def test_missing_and_outside(self):
        with fixture() as host:
            self.assertNotEqual(self.run_cli("capture", host + "/bad"), 0)
        snap = century.Snapshot(self.root)
        self.assertEqual(
            set(snap.data["issues"]), {host + "/missing", "https://example.invalid/not-here"}
        )
        self.assertEqual(snap.resources[host + "/missing"]["status"], 404)

    def test_external_redirect(self):
        with fixture() as host:
            self.assertNotEqual(self.run_cli("capture", host + "/away"), 0)
        snap = century.Snapshot(self.root)
        self.assertEqual(list(snap.resources), [host + "/away"])
        self.assertIn("https://example.invalid/", snap.data["issues"])

    def test_redirect(self):
        with fixture() as host:
            self.assertEqual(self.run_cli("capture", host + "/moved"), 0)
        snap = century.Snapshot(self.root)
        self.assertEqual(snap.resources[host + "/moved"]["status"], 302)
        self.assertEqual(snap.data["pages"][0]["final"], host + "/")
        self.assertEqual(self.run_cli("check"), 0)


if __name__ == "__main__":
    unittest.main()

"""Record public pages as WARC and replay them under their original URLs."""

import argparse
import json
import shutil
import time
from base64 import b64encode
from collections import deque
from datetime import UTC, datetime
from hashlib import file_digest, sha256
from http.client import HTTPException
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urldefrag, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from playwright.sync_api import Error, sync_playwright
from warcio.archiveiterator import ArchiveIterator
from warcio.statusandheaders import StatusAndHeaders
from warcio.warcwriter import WARCWriter


def origin(url):
    parsed = urlsplit(url)
    if parsed.scheme in ("http", "https") and parsed.hostname and parsed.username is None:
        host = parsed.hostname.encode("idna").decode("ascii")
        if ":" in host:
            host = f"[{host}]"
        port = parsed.port
        if port and port != {"http": 80, "https": 443}[parsed.scheme]:
            host += f":{port}"
        return f"{parsed.scheme}://{host}"
    return None


class NoRedirect(HTTPRedirectHandler):
    # Chromium handles each redirect so its destination must pass the same scope check.
    def redirect_request(self, *args):
        return None


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


class Snapshot:
    def __init__(self, root, sources=None):
        self.root = root
        self.warc = root / "site.warc.gz"
        self.index = root / "index.json"
        self.issues = {}
        self.recording = sources is not None
        if self.recording:
            root.mkdir(parents=True, exist_ok=False)
            self.warc.touch()
            self.http = build_opener(NoRedirect())
            self.next_request = 0
            self.data = {
                "started_utc": datetime.now(UTC).isoformat(),
                "sources": sources,
                "pages": [],
                "resources": {},
                "issues": self.issues,
            }
        else:
            self.data = json.loads(self.index.read_text("utf-8"))
            if digest(self.warc) != self.data["warc_sha256"]:
                raise ValueError("WARC SHA-256 校验失败")
        self.resources = self.data["resources"]

    def save(self):
        self.data["warc_sha256"] = digest(self.warc)
        temp = self.index.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), "utf-8")
        temp.replace(self.index)

    def fetch(self, url, browser_headers):
        # Do not forward browser cookies, authorization, form data or range requests.
        headers = {
            k: v
            for k, v in browser_headers.items()
            if k.lower() in ("accept", "accept-language", "user-agent")
        }
        headers["Accept-Encoding"] = "identity"
        time.sleep(max(0, self.next_request - time.monotonic()))
        self.next_request = time.monotonic() + 0.5
        try:
            response = self.http.open(Request(url, headers=headers), timeout=20)
        except HTTPError as error:
            response = error  # Keep redirects and error pages as evidence too.
        with response:
            body = response.read(64 * 1024**2 + 1)
            if len(body) > 64 * 1024**2:
                raise ValueError("单个文件超过 64 MiB")
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("服务器未返回 identity 编码")
            headers = [
                (k, v)
                for k, v in response.headers.items()
                if k.lower()
                not in {
                    "set-cookie",
                    "set-cookie2",
                    "connection",
                    "transfer-encoding",
                    "keep-alive",
                    "proxy-authenticate",
                    "content-length",
                }
            ]
            status = response.status
            http = StatusAndHeaders(f"{status} {response.reason}", headers, protocol="HTTP/1.1")
        with self.warc.open("ab") as out:
            offset = out.tell()
            writer = WARCWriter(out, gzip=True)
            record = writer.create_warc_record(
                url, "response", payload=BytesIO(body), length=len(body), http_headers=http
            )
            with record.raw_stream:
                writer.write_record(record)
        self.resources[url] = {
            "offset": offset,
            "status": status,
            "type": http.get_header("Content-Type"),
            "bytes": len(body),
            "sha256": sha256(body).hexdigest(),
        }

    def read(self, url):
        entry = self.resources[url]
        with self.warc.open("rb") as f:
            f.seek(entry["offset"])
            record = next(ArchiveIterator(f))
            body = record.raw_stream.read()
            if (
                record.rec_headers["WARC-Target-URI"] != url
                or sha256(body).hexdigest() != entry["sha256"]
            ):
                raise ValueError(f"资源校验失败 {url}")
            status = int(record.http_headers.get_statuscode())
            if status != entry["status"] or len(body) != entry["bytes"]:
                raise ValueError(f"响应元数据校验失败 {url}")
            return status, record.http_headers.headers, body

    def attach(self, page):
        # Page-level Playwright routes skip redirected requests. CDP pauses each hop.
        session = page.context.new_cdp_session(page)
        session.on("Fetch.requestPaused", lambda event: self.respond(session, event))
        session.send("Fetch.enable")

    def respond(self, session, event):
        req = event["request"]
        url = urldefrag(req["url"]).url
        request_id = event["requestId"]
        try:
            if req["method"] != "GET" or origin(url) not in self.data["sources"]:
                raise ValueError("范围外或非 GET 请求")
            if url not in self.resources:
                if not self.recording:
                    raise ValueError("离线存档中没有此资源")
                if url in self.issues:
                    raise ValueError(self.issues[url])
                self.fetch(url, req["headers"])
            status, headers, body = self.read(url)
            if status >= 400:
                self.issues[url] = f"HTTP {status}"
            session.send(
                "Fetch.fulfillRequest",
                {
                    "requestId": request_id,
                    "responseCode": status,
                    "responseHeaders": [{"name": k, "value": v} for k, v in headers],
                    "body": b64encode(body).decode("ascii"),
                },
            )
        except (HTTPException, OSError, ValueError) as exc:
            self.issues[url] = str(exc)
            session.send(
                "Fetch.failRequest", {"requestId": request_id, "errorReason": "BlockedByClient"}
            )


def render(context, snap, url):
    page = context.new_page()
    snap.attach(page)
    try:
        response = page.goto(url, timeout=90000)
        if not response or not response.ok:
            raise ValueError(f"无法加载 {url}")
        page.wait_for_timeout(500)
        links = set()
        for frame in page.frames:
            for link in frame.locator("a[href],area[href]").evaluate_all(
                "(els) => els.map(a => a.href).filter(h => typeof h === 'string')"
            ):
                if origin(link):
                    links.add(urldefrag(link).url)
        png = page.screenshot(full_page=True, animations="disabled")
        return {
            "url": url,
            "final": page.url,
            "title": page.title(),
            "encoding": page.evaluate("document.characterSet"),
            "links": sorted(links),
        }, png
    finally:
        page.close()


def capture(context, snap, start, limit):
    queue = deque([start])
    seen = set()
    attempts = 0
    try:
        while queue and attempts < limit:
            url = queue.popleft()
            if url in seen:
                continue
            seen.add(url)
            attempts += 1
            print("GET", url, flush=True)
            try:
                info, png = render(context, snap, url)
            except (Error, ValueError) as exc:
                snap.issues.setdefault(url, str(exc))
                continue
            name = f"page-{len(snap.data['pages']) + 1:04d}.png"
            (snap.root / name).write_bytes(png)
            info["screenshot"] = name
            snap.data["pages"].append(info)
            seen.add(urldefrag(info["final"]).url)
            queue.extend(
                link for link in info["links"] if origin(link) == origin(start) and link not in seen
            )
    finally:
        snap.data["pending"] = sorted(set(queue) - seen)
        snap.save()


def verify(context, snap):
    for url in snap.resources:
        snap.read(url)
    for entry in snap.data["pages"]:
        url = entry["url"]
        try:
            info, png = render(context, snap, url)
        except (Error, ValueError) as exc:
            snap.issues.setdefault(url, str(exc))
            continue
        if (
            any(entry[k] != info[k] for k in info)
            or (snap.root / entry["screenshot"]).read_bytes() != png
        ):
            snap.issues[url] = "离线页面信息或截图不同"
        else:
            print("MATCH", url)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ["capture", "check", "open"]:
        cmd = commands.add_parser(action)
        cmd.add_argument("directory", type=Path)
        if action == "capture":
            cmd.add_argument("url")
            cmd.add_argument("--asset-origin", action="append", default=[])
            cmd.add_argument("--pages", type=int, default=1)
    args = parser.parse_args()
    sources = None
    if args.action == "capture":
        sources = [origin(u) for u in [args.url, *args.asset_origin]]
        if None in sources or args.pages < 1:
            parser.error("需要 http(s) URL 和正整数页数")
        if args.directory.exists():
            parser.error("目录已存在，请为新快照指定新目录")
    snap = Snapshot(args.directory, sources)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=shutil.which("chromium"),
            args=["--host-resolver-rules=MAP * ~NOTFOUND"],
            headless=args.action != "open",
        )
        context = browser.new_context(
            offline=True,
            service_workers="block",
            locale="ja-JP",
            timezone_id="Asia/Tokyo",
            viewport={"width": 1280, "height": 960},
        )
        context.route_web_socket("**/*", lambda ws: ws.close())
        if snap.recording:
            snap.data["browser"] = browser.version
            capture(context, snap, args.url, args.pages)
        elif args.action == "check":
            verify(context, snap)
        elif snap.data["pages"]:
            page = context.new_page()
            snap.attach(page)
            page.goto(snap.data["pages"][0]["url"])
            page.wait_for_event("close", timeout=0)
        browser.close()
    issues = {**snap.data["issues"], **snap.issues}
    pages = len(snap.data["pages"])
    print(
        f"{pages} 页，{len(snap.resources)} 个响应，{len(issues)} 个问题，"
        f"{len(snap.data['pending'])} 个待访问链接"
    )
    for url, reason in issues.items():
        print(reason, url)
    return int(bool(issues) or not pages)


if __name__ == "__main__":
    raise SystemExit(main())

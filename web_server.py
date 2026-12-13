"""Serve only the reconstructed public tree. Never execute legacy CGI or SSI."""

import argparse
import json
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from urllib.parse import parse_qsl, urlencode, urlsplit


def request_key(url):
    part = urlsplit(url)
    fields = sorted(parse_qsl(part.query, keep_blank_values=True))
    return part.path + ("?" + urlencode(fields) if fields else "")


class SiteHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def list_directory(self, path):
        self.send_error(404)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Robots-Tag", "noindex, noarchive")
        self.send_header(
            "Content-Security-Policy",
            "form-action 'none'; connect-src 'none'; object-src 'none'; "
            "frame-src 'self' about:; img-src 'self' data:; base-uri 'none'",
        )
        super().end_headers()

    def do_POST(self):
        self.send_error(405, "Read-only archive")

    def send_head(self):
        part = urlsplit(self.path)
        key = request_key(self.path)
        routes = self.server.routes
        # Aliases are in the same directory, so original relative links still work.
        target = routes["aliases"].get(key)
        if not target and not part.path.endswith((".cgi", ".php")):
            target = routes["aliases"].get(part.path)
        if target:
            self.path = target
        elif key in routes["captures"]:
            # The captured document uses the _history/ directory as its relative base.
            self.send_response(302)
            self.send_header("Location", routes["captures"][key])
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        return super().send_head()


@contextmanager
def serve(root, port=0, host="127.0.0.1"):
    public = root / "public"
    if not (public / "index.html").is_file():
        raise FileNotFoundError(public / "index.html")
    routes = json.loads((root / "routes.json").read_text(encoding="utf-8"))
    handler = partial(SiteHandler, directory=str(public))
    with ThreadingHTTPServer((host, port), handler) as server:
        server.routes = routes
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://{host}:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    here = Path(__file__).resolve().parent
    default_root = here if (here / "public").exists() else here / "website"
    parser.add_argument("--root", type=Path, default=default_root)
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    try:
        with serve(args.root.resolve(), args.port, args.host) as address:
            print("Century  " + address + "    (Ctrl+C 停止)", flush=True)
            print("2003     " + address + "2003/\n目录     " + address + "archive.html", flush=True)
            Event().wait()
    except KeyboardInterrupt:
        pass

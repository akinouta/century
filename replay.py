"""Serve only the offline files at a loopback address."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def list_directory(self, path):
        self.send_error(404)


@contextmanager
def serve(site, port=0):
    if not (site / "index.html").is_file():
        raise FileNotFoundError(site / "index.html")
    with ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=site)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    if (directory / "site" / "index.html").exists():
        directory = directory / "site"
    try:
        with serve(directory, args.port) as address:
            print("Century  " + address + "   (Ctrl+C 停止)", flush=True)
            Event().wait()
    except KeyboardInterrupt:
        pass

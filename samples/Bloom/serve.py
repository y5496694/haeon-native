"""Single-file game host for the loopback Narae Bird connector."""

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "index.html"


class Game(BaseHTTPRequestHandler):
    def respond(self, head=False):
        path = urlsplit(self.path).path
        if path not in {
            "/",
            "/index.html",
            "/haryeon-bloom/",
            "/haryeon-bloom/index.html",
        }:
            self.send_error(404)
            return
        body = PAGE.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def do_HEAD(self):
        self.respond(True)

    def do_GET(self):
        self.respond()


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Game).serve_forever()

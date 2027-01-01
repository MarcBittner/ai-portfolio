"""Hands out the page's files. The check itself runs in the visitor's browser."""

import gzip
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STATIC = Path(__file__).resolve().parent / "static"
TYPES = {".html": "text/html", ".css": "text/css", ".mjs": "text/javascript",
         ".json": "application/json", ".gz": "text/plain"}
# Only files that were there at start are served, so no address can reach another one.
FILES = {f"/{p.relative_to(STATIC).as_posix()}": p for p in STATIC.rglob("*") if p.suffix in TYPES}
FILES["/"] = STATIC / "index.html"


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return self.send(200, b"ok", "text/plain")
        file = FILES.get(path)
        if file is None:
            return self.send(404, b"not found", "text/plain")
        body, packed = file.read_bytes(), file.suffix == ".gz"
        if packed and "gzip" not in self.headers.get("Accept-Encoding", ""):
            body, packed = gzip.decompress(body), False
        self.send(200, body, TYPES[file.suffix], packed)

    do_HEAD = do_GET

    def send(self, status, body, kind, packed=False):
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        if packed:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


def make_server(port):
    return ThreadingHTTPServer(("0.0.0.0", port), Handler)


def main():
    make_server(int(os.environ.get("PORT", "8080"))).serve_forever()

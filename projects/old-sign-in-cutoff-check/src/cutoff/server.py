"""One page and its data. Read-only: every answer is worked out from the choice in the request."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .view import loaded, view

PAGE = Path(__file__).parent / "web" / "index.html"


def respond(target: str) -> tuple:
    """(status, content type, body) for a GET."""
    url = urlsplit(target)
    if url.path == "/health":
        return 200, "text/plain", "ok"
    if url.path == "/":
        page = PAGE.read_text().replace("{{loaded}}", loaded())
        return 200, "text/html; charset=utf-8", page
    if url.path == "/api/check":
        choice = parse_qs(url.query).get("choice", ["1"])[0]
        if choice not in ("1", "2", "3"):
            return 422, "application/json", json.dumps({"error": "choice must be 1, 2 or 3"})
        return 200, "application/json", json.dumps(view(int(choice)))
    return 404, "text/plain", "not found"


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def do_GET(self):
        status, kind, body = respond(self.path)
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    do_HEAD = do_GET


def main():
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()

"""The web server: one page, its script and style, and one read-only address for the data. Nothing is stored."""

import json
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from . import funds, view

WEB = Path(__file__).parent / "web"
PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
LONGEST_QUERY = 300


class Handler(BaseHTTPRequestHandler):
    server_version = "pricecheck"
    sys_version = ""
    timeout = 20

    def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: HTTPStatus, data: dict) -> None:
        self._send(status, json.dumps(data).encode(), "application/json")

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path == "/health":
            self._json(HTTPStatus.OK, {"ok": True})
        elif url.path in PAGES:
            name, content_type = PAGES[url.path]
            self._send(HTTPStatus.OK, (WEB / name).read_bytes(), content_type)
        elif url.path == "/api/view":
            if len(url.query) > LONGEST_QUERY:
                self._json(HTTPStatus.REQUEST_URI_TOO_LONG, {"error": "The address is too long."})
                return
            query = dict(parse_qsl(url.query))
            key = query.get("fund", funds.KEYS[0])
            if key not in funds.KEYS:
                self._json(HTTPStatus.NOT_FOUND, {"error": "There is no such fund."})
                return
            choices = {int(k[1:]): v for k, v in query.items() if re.fullmatch(r"c\d{1,2}", k)}
            self._json(HTTPStatus.OK, view.view(key, query.get("run") == "1", choices))
        else:
            self._json(HTTPStatus.NOT_FOUND, {"error": "Not found."})

    do_HEAD = do_GET


def main() -> None:
    port = int(os.environ.get("PORT", "8080"))
    print(f"listening on {port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()

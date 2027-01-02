"""The live page: applies the limits to the saved measurements at each press. Standard library only."""

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import decide, lot

STATIC = Path(__file__).parent / "static"
PHOTO = re.compile(r"/photos/(R[1-6]-[0-9]{2})\.jpg")
FILES = {
    "/": (STATIC / "index.html", "text/html; charset=utf-8"),
    "/app.js": (STATIC / "app.js", "text/javascript; charset=utf-8"),
    "/style.css": (STATIC / "style.css", "text/css; charset=utf-8"),
    "/approved.png": (lot.DATA / "approved.png", "image/png"),
}


def answer(target: str) -> tuple[int, str, bytes, dict]:
    url = urlsplit(target)
    path = url.path
    if path == "/health":
        return 200, "application/json", b'{"status":"ok"}', {}
    if path == "/api/info":
        return 200, "application/json", json.dumps({"record": lot.RECORD, "labels": len(lot.MEASURED)}).encode(), {}
    if path in FILES:
        file, kind = FILES[path]
        return 200, kind, file.read_bytes(), {}
    found = PHOTO.fullmatch(path)
    if found and (lot.DATA / "photos" / f"{found[1]}.jpg").is_file():
        return 200, "image/jpeg", (lot.DATA / "photos" / f"{found[1]}.jpg").read_bytes(), {}
    if path in ("/api/check", "/record.csv"):
        setting = parse_qs(url.query).get("setting", ["middle"])[0]
        if setting not in decide.SETTINGS:
            return 422, "application/json", b'{"error":"The setting is loose, middle or strict."}', {}
        if path == "/api/check":
            return 200, "application/json", json.dumps(lot.check(setting)).encode(), {}
        name = f"inspection-record-{setting}.csv"
        return 200, "text/csv; charset=utf-8", lot.record_csv(setting), {
            "Content-Disposition": f'attachment; filename="{name}"'}
    return 404, "application/json", b'{"error":"There is nothing at this address."}', {}


class Handler(BaseHTTPRequestHandler):
    # A silent connection is dropped, so it cannot hold a thread for ever.
    timeout = 30

    def do_GET(self, body: bool = True) -> None:
        status, kind, content, extra = answer(self.path)
        self.send_response(status)
        headers = {"Content-Type": kind, "Content-Length": str(len(content)), "X-Content-Type-Options": "nosniff",
                   "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'", **extra}
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        if body:
            self.wfile.write(content)

    def do_HEAD(self) -> None:
        self.do_GET(body=False)

    def log_message(self, *args) -> None:
        """Nothing about visitors is written down."""


def make_server(port: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    make_server(int(os.environ.get("PORT", "8080"))).serve_forever()


if __name__ == "__main__":
    main()

"""The web server. It keeps nothing: what a visitor has chosen and approved lives in their page."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from reportforecast import engine, views

WEB = Path(__file__).parent / "web"
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
MAX_BODY = 500


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src data:")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            return self.send(200, {"ok": True})
        if path == "/api/start":
            return self.send(200, views.start(self.server.estate))
        if path in FILES:
            name, kind = FILES[path]
            return self.send(200, (WEB / name).read_bytes(), kind)
        return self.send(404, {"error": "There is no such page."})

    do_HEAD = do_GET

    def do_POST(self):
        action = {"/api/check": views.check, "/api/approve": views.approve}.get(self.path)
        if action is None:
            return self.send(404, {"error": "There is no such page."})
        length = self.headers.get("Content-Length", "")
        if not length.isdigit():
            return self.send(400, {"error": "The request has no length."})
        if int(length) > MAX_BODY:
            # Read what was sent before answering, so the answer is not lost to a reset.
            self.rfile.read(min(int(length), 65536))
            return self.send(413, {"error": "The request is too long."})
        try:
            asked = json.loads(self.rfile.read(int(length)))
            choice, approved = str(asked["choice"]), asked["approved"]
        except (ValueError, TypeError, KeyError):
            return self.send(400, {"error": "The request is not one this page sends."})
        try:
            return self.send(200, action(self.server.estate, choice, approved))
        except views.Refused as refused:
            return self.send(409, {"error": str(refused)})


def make(address):
    httpd = ThreadingHTTPServer(address, Handler)
    httpd.estate = engine.load()
    return httpd


def main():
    make(("0.0.0.0", int(os.environ.get("PORT", "8080")))).serve_forever()


if __name__ == "__main__":
    main()

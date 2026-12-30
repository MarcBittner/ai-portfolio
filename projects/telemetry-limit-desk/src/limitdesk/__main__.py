import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .engine import DEFAULT_RULES, KINDS, SEVERITIES, RuleError, replay
from .fleet import CHANNELS, build

WEB = Path(__file__).resolve().parent / "web"
FILES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
DATA = build()


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.send_header("cache-control", "private, no-store")
        self.send_header("x-content-type-options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def reply(self, status: int, data: dict) -> None:
        self.send(status, json.dumps(data).encode(), "application/json")

    def do_GET(self) -> None:
        path = self.path.split("?")[0]
        if path == "/health":
            self.reply(200, {"ok": True})
        elif path == "/api/fleet":
            self.reply(200, {"data": DATA, "channels": CHANNELS, "kinds": KINDS, "severities": SEVERITIES, "rules": DEFAULT_RULES})
        elif path in FILES:
            name, kind = FILES[path]
            self.send(200, (WEB / name).read_bytes(), kind)
        else:
            self.reply(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path != "/api/run":
            return self.reply(404, {"error": "not found"})
        try:
            size = int(self.headers.get("content-length") or 0)
            if not 0 < size <= 20000:
                return self.reply(413, {"error": 'field "rules": the request is empty or too large'})
            body = json.loads(self.rfile.read(size))
            self.reply(200, replay(DATA, body.get("rules") if isinstance(body, dict) else None))
        except RuleError as error:
            self.reply(422, {"error": str(error), "field": error.field})
        except (ValueError, RecursionError):
            self.reply(400, {"error": "the request is not valid JSON"})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()

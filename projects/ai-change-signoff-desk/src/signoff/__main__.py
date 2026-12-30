from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import core

PAGE = Path(__file__).with_name("static") / "index.html"


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def send(self, status: int, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif path == "/health":
            self.send(200, {"ok": True})
        elif path == "/api/start":
            self.send(200, {"changes": [core.view(i, []) for i in core.CHANGES], "impact": core.impact(),
                            "people": core.PEOPLE, "pin": core.PIN})
        else:
            self.send(404, {"error": "not found"})

    do_HEAD = do_GET

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= 40_000:
                raise core.Refused("Request too large or empty")
            body = json.loads(self.rfile.read(size))
            if self.path == "/api/act":
                self.send(200, core.act(body["id"], body["trail"], body["action"]))
            elif self.path == "/api/check":
                self.send(200, core.view(body["id"], body["trail"]))
            else:
                self.send(404, {"error": "not found"})
        except core.Refused as e:
            self.send(400, {"error": str(e)})
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            self.send(400, {"error": "Request not understood"})

    def log_message(self, *args):
        pass


def main():
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    main()

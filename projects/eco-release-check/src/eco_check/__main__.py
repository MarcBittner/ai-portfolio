import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .check import BadInput, check, sample_data

PAGE = (Path(__file__).parent / "web" / "index.html").read_bytes()
MAX_BODY = 60_000


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def reply(self, status, body, kind="application/json"):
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
            self.reply(200, PAGE, "text/html; charset=utf-8")
        elif path == "/health":
            self.reply(200, {"ok": True})
        elif path == "/api/sample":
            self.reply(200, sample_data())
        else:
            self.reply(404, {"error": "not found"})

    do_HEAD = do_GET

    def do_POST(self):
        if self.path != "/api/check":
            return self.reply(404, {"error": "not found"})
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self.reply(411, {"error": "request: send a length", "field": "request"})
        if not 0 <= size <= MAX_BODY:
            return self.reply(413, {"error": "request: too large", "field": "request"})
        try:
            self.reply(200, check(json.loads(self.rfile.read(size))))
        except BadInput as e:
            self.reply(400, {"error": str(e), "field": e.field})
        except (ValueError, RecursionError):
            self.reply(400, {"error": "request: not valid JSON", "field": "request"})


def main():
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    main()

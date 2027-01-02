"""The server: the page, /health and the one action. Standard library only; it keeps nothing."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from claimfix.report import Refused, run

WEB = Path(__file__).parent / "web"
FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
MAX_BODY = 2000


class Handler(BaseHTTPRequestHandler):
    server_version = "claimfix"
    sys_version = ""
    timeout = 10

    def _send(self, status, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src data:")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            return self._send(200, {"status": "ok"})
        if path in FILES:
            name, content_type = FILES[path]
            return self._send(200, (WEB / name).read_bytes(), content_type)
        return self._send(404, {"error": "not found"})

    do_HEAD = do_GET

    def do_POST(self):
        if self.path.split("?")[0] != "/api/check":
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._send(422, {"error": "bad length"})
        if not 0 <= length <= MAX_BODY:
            return self._send(413, {"error": "too long"})
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("an object is expected")
            report = run(body.get("choices", {}))
        except Refused as refusal:
            return self._send(409, {"error": str(refusal)})
        except (ValueError, TypeError, RecursionError):
            return self._send(422, {"error": "That request cannot be read."})
        return self._send(200, report)

    def log_message(self, format, *args):
        pass


def make_server(host, port):
    return ThreadingHTTPServer((host, port), Handler)


def main():
    make_server("0.0.0.0", int(os.environ.get("PORT") or 8080)).serve_forever()


if __name__ == "__main__":
    main()

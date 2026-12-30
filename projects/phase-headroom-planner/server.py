import json
import os
import pathlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import engine

WEB = pathlib.Path(__file__).parent / "web"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            return self.reply(200, {"ok": True})
        if path == "/api/sample":
            return self.reply(200, engine.sample())
        if path in FILES:
            name, kind = FILES[path]
            return self.reply(200, (WEB / name).read_bytes(), kind)
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= 20000:
                raise ValueError("request: empty or larger than 20 KB")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("request: must be an object")
            if self.path == "/api/analyse":
                return self.reply(200, engine.analyse(body.get("plan")))
            if self.path == "/api/test":
                return self.reply(200, engine.failure_test(body.get("plan"), body.get("phase")))
            self.reply(404, {"error": "not found"})
        except (ValueError, TypeError, AttributeError, OverflowError, RecursionError) as error:
            self.reply(400, {"error": str(error)})


def main():
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    main()

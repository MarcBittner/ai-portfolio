import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .design import FIELDS, Invalid, plan

STATIC = Path(__file__).parent / "static"
PAGES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/app.css": ("app.css", "text/css")}
LIMIT = 4000


class Handler(BaseHTTPRequestHandler):
    timeout = 15
    server_version = "trialplan"
    sys_version = ""

    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self.send(200, {"ok": True})
        elif path == "/api/defaults":
            self.send(200, {name: spec[0] for name, spec in FIELDS.items()})
        elif path in PAGES:
            name, kind = PAGES[path]
            self.send(200, (STATIC / name).read_bytes(), kind)
        else:
            self.send(404, {"error": "Not found.", "field": None})

    do_HEAD = do_GET

    def do_POST(self):
        if self.path != "/api/plan":
            return self.send(404, {"error": "Not found.", "field": None})
        try:
            size = int(self.headers.get("Content-Length", ""))
            if not 0 < size <= LIMIT:
                raise Invalid("body", "The request is empty or too large.")
            self.send(200, plan(json.loads(self.rfile.read(size))))
        except Invalid as error:
            self.send(400, {"error": str(error), "field": error.field})
        except (ValueError, RecursionError):
            self.send(400, {"error": "Send the settings as one JSON object.", "field": "body"})


def main():
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    main()

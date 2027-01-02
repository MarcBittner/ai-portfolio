"""Serves the page and the saved results of the plugin's run. No rule is repeated here."""

import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("APP_ROOT", HERE.parents[1]))
PLUGIN = ROOT / "plugin" / "lead-matching" / "includes"
HTML = "text/html; charset=utf-8"
JSON = "application/json"
CODE = "text/plain; charset=utf-8"

# A fixed table: nothing the visitor types ever becomes a file name.
ROUTES = {
    "/": (HERE / "web" / "index.html", HTML),
    "/app.js": (HERE / "web" / "app.js", "text/javascript; charset=utf-8"),
    "/style.css": (HERE / "web" / "style.css", "text/css; charset=utf-8"),
    "/results.json": (ROOT / "data" / "results.json", JSON),
    "/results-week2.json": (ROOT / "data" / "results-week2.json", JSON),
    "/code/matcher": (PLUGIN / "class-person-matcher.php", CODE),
    "/code/sender": (PLUGIN / "class-sender.php", CODE),
}


class Handler(BaseHTTPRequestHandler):
    server_version = "callpage"
    sys_version = ""
    timeout = 20

    def log_message(self, *args) -> None:
        """No request log: visitors' addresses are not kept."""

    def _send(self, status: int, body: bytes, kind: str, head: bool) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def _serve(self, head: bool) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/health":
            self._send(200, b'{"ok": true}', JSON, head)
        elif path in ROUTES and ROUTES[path][0].is_file():
            file, kind = ROUTES[path]
            self._send(200, file.read_bytes(), kind, head)
        else:
            self._send(404, b"not found", CODE, head)

    def do_GET(self) -> None:
        self._serve(head=False)

    def do_HEAD(self) -> None:
        self._serve(head=True)


def make_server(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("0.0.0.0", port), Handler)


def main() -> None:
    make_server(int(os.environ.get("PORT", "8080"))).serve_forever()

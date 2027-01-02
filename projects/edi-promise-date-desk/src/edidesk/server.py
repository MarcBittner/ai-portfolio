"""Serves the page, the seven tickets with their covered files, and /health. Standard library only."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

from edidesk.cover import cover

ROOT = Path(os.environ.get("APP_ROOT") or Path(__file__).resolve().parents[2])
TYPES = {"index.html": "text/html", "style.css": "text/css", "edi_checks.js": "text/javascript",
         "desk_plan.js": "text/javascript", "page.js": "text/javascript"}


def tickets_answer():
    rows = json.loads((ROOT / "data" / "tickets.json").read_text())
    for row in rows:
        row["text"] = cover((ROOT / "data" / "files" / row["file"]).read_bytes().decode("ascii"))
    return json.dumps(rows).encode()


def routes():
    """Every address the server answers. Anything else is not found."""
    table = {f"/{name}": (f"{kind}; charset=utf-8", (ROOT / "web" / name).read_bytes()) for name, kind in TYPES.items()}
    table["/"] = table["/index.html"]
    table["/api/tickets"] = ("application/json", tickets_answer())
    table["/health"] = ("application/json", b'{"status": "ok"}')
    return table


class Handler(BaseHTTPRequestHandler):
    table: ClassVar[dict] = {}
    server_version = "edidesk"
    sys_version = ""
    timeout = 20

    def do_GET(self):
        self._answer(send_body=True)

    def do_HEAD(self):
        self._answer(send_body=False)

    def _answer(self, send_body):
        found = self.table.get(self.path.split("?", 1)[0])
        status = 200 if found else 404
        kind, body = found or ("text/plain; charset=utf-8", b"Not found")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        self.end_headers()
        if send_body:
            self.wfile.write(body)


def make_server(port, host="0.0.0.0"):
    Handler.table = routes()
    return ThreadingHTTPServer((host, port), Handler)


def main():
    port = int(os.environ.get("PORT") or 8080)
    print(f"listening on port {port}", flush=True)
    make_server(port).serve_forever()


if __name__ == "__main__":
    main()

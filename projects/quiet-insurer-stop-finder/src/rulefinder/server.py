"""The page, its four answers and /health. Standard library only; nothing a visitor sends is kept."""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from rulefinder import report, store, world

HERE = Path(__file__).parent
TYPES = {"index.html": "text/html", "style.css": "text/css", "page.js": "text/javascript"}


class Answers:
    """The four days, each worked out once. One lock: the days share one database."""

    def __init__(self):
        self.lock = threading.Lock()
        self.db = None
        self.done = {}

    def _core(self, day):
        with self.lock:
            if day not in self.done:
                self.db = self.db or store.load(world.page_world())
                self.done[day] = report.core(self.db, day)
            return self.done[day]

    def get(self, day):
        i = report.DAYS.index(day)
        other = report.DAYS[i + 1] if day != report.TODAY else report.DAYS[i - 1]
        results = {d: self._core(d) for d in (day, other)}
        count = HERE / "count.json"
        return json.dumps(results[day] | {"moved": report.moved(results, day),
                                          "count": json.loads(count.read_text()) if count.exists() else None}).encode()

    def warm(self):
        for day in reversed(report.DAYS):
            self._core(day)


class Handler(BaseHTTPRequestHandler):
    server_version = "rulefinder"
    sys_version = ""
    timeout = 20
    answers: Answers

    def do_GET(self):
        self._answer(send_body=True)

    def do_HEAD(self):
        self._answer(send_body=False)

    def _answer(self, send_body):
        path, _, query = self.path.partition("?")
        name = "index.html" if path == "/" else path[1:]
        status, kind, body = 404, "text/plain", b"Not found"
        if name in TYPES:
            status, kind, body = 200, TYPES[name], (HERE / "web" / name).read_bytes()
        elif path == "/health":
            status, kind, body = 200, "application/json", b'{"status": "ok"}'
        elif path == "/api/result":
            day = parse_qs(query).get("day", [report.TODAY])[0]
            if day in report.DAYS:
                status, kind, body = 200, "application/json", self.answers.get(day)
            else:
                status, kind, body = 422, "text/plain", b"Choose one of the four days."
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        self.end_headers()
        if send_body:
            self.wfile.write(body)


def make_server(port, host="0.0.0.0", warm=True):
    Handler.answers = Answers()
    if warm:
        threading.Thread(target=Handler.answers.warm, daemon=True).start()
    return ThreadingHTTPServer((host, port), Handler)


def main():
    port = int(os.environ.get("PORT") or 8080)
    print(f"listening on port {port}", flush=True)
    make_server(port).serve_forever()

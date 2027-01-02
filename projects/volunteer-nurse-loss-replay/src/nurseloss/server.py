"""The live page. Standard library only. Nothing a visitor does is kept, so visitors never see each other."""

import json
import os
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import season as counting
from .replay import CHANGES
from .score import score

STATIC = Path(__file__).parent / "static"
FILES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"),
         "/style.css": ("style.css", "text/css; charset=utf-8")}
JSON = "application/json"


@lru_cache(maxsize=1)
def season() -> counting.Season:
    return counting.load()


def reply(status: int, body: dict) -> tuple[int, str, bytes]:
    return status, JSON, json.dumps(body).encode()


def answer(target: str) -> tuple[int, str, bytes]:
    url = urlsplit(target)
    if url.path == "/health":
        return reply(200, {"status": "ok"})
    if url.path in FILES:
        name, kind = FILES[url.path]
        return 200, kind, (STATIC / name).read_bytes()
    if url.path == "/api/result":
        change = parse_qs(url.query).get("change", ["none"])[0]
        if change not in CHANGES:
            return reply(422, {"error": "Choose one of the four changes in the menu."})
        return reply(200, season().view(change))
    if url.path == "/api/behind":
        return reply(200, {**season().details(), "count": score(season())})
    return reply(404, {"error": "There is nothing at this address."})


class Handler(BaseHTTPRequestHandler):
    # A silent connection is dropped, so it cannot hold a thread for ever.
    timeout = 30

    def do_GET(self, body: bool = True) -> None:
        status, kind, content = answer(self.path)
        self.send_response(status)
        for key, value in (("Content-Type", kind), ("Content-Length", str(len(content))),
                           ("X-Content-Type-Options", "nosniff"), ("Content-Security-Policy", "default-src 'self'")):
            self.send_header(key, value)
        self.end_headers()
        if body:
            self.wfile.write(content)

    def do_HEAD(self) -> None:
        self.do_GET(body=False)

    def log_message(self, *args) -> None:
        """Nothing about visitors is written down."""


def make_server(port: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    season()
    make_server(int(os.environ.get("PORT", "8080"))).serve_forever()


if __name__ == "__main__":
    main()

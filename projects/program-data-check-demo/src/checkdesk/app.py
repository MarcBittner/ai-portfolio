"""HTTP: the page and three JSON routes. Nothing a visitor sends is stored."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import data, engine

PAGE = Path(__file__).with_name("index.html")
MAX_BODY = 4_000


def run_route(body: dict) -> dict:
    program = engine.program_of(body.get("program", "renewals"))
    extra = engine.record_of(program, body.get("record"))
    age = engine.age_of(program, body.get("max_age_days"))
    return {"programs": engine.overview(program, extra, {program: age}), "added_to": program if extra else None}


def review_route(body: dict) -> dict:
    return engine.review(engine.program_of(body.get("program")), body.get("change"))


def approve_route(body: dict) -> dict:
    return engine.approve(engine.program_of(body.get("program")), body.get("change"), body.get("reviewer"))


ROUTES = {"/api/run": run_route, "/api/review": review_route, "/api/approve": approve_route}


def meta() -> dict:
    return {
        "load_date": data.LOAD_DATE.isoformat(),
        "programs": [{"id": k, "name": p["name"], "prefix": p["prefix"], "max_age_days": p["max_age_days"],
                      "source_columns": p["columns"]} for k, p in data.PROGRAMS.items()],
        "changes": [{"id": k, "title": c["title"]} for k, c in data.CHANGES.items()],
        "checks": [{"title": t, "sql": sql} for _, t, _, sql in engine.CHECKS],
    }


def handle(path: str, raw: bytes) -> tuple[int, dict]:
    if path not in ROUTES:
        return 404, {"error": "path: not found"}
    try:
        body = json.loads(raw or b"{}")
    except (ValueError, RecursionError):
        return 400, {"error": "body: not JSON"}
    if not isinstance(body, dict):
        return 400, {"error": "body: must be a JSON object"}
    try:
        return 200, ROUTES[path](body)
    except ValueError as exc:
        return 422, {"error": str(exc)}


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def _send(self, status: int, payload: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def do_GET(self) -> None:
        path = self.path.split("?")[0]
        if path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/meta":
            self._send(200, json.dumps(meta()).encode())
        elif path == "/health":
            self._send(200, b'{"ok": true}')
        elif path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
        else:
            self._send(404, b'{"error": "path: not found"}')

    do_HEAD = do_GET

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self.close_connection = True
            self._send(413, b'{"error": "body: too large"}')
            return
        status, reply = handle(self.path.split("?")[0], self.rfile.read(length))
        self._send(status, json.dumps(reply).encode())


def main() -> None:
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import access, ops, sqlgate

PAGE = next(p for p in (Path(__file__).parent / "index.html", Path(__file__).parents[2] / "web" / "index.html") if p.exists())
MAX_BODY = 20_000


def start():
    tasks = {k: {f: v[f] for f in ("title", "ai", "fixed")} for k, v in sqlgate.TASKS.items()}
    roles = {s: {"read": sorted(access.READERS[s]), "write": sorted(access.WRITERS[s])} for s in access.READERS}
    return {"grants": access.SAMPLE, "tasks": tasks, "roles": roles}


def handle(method, url, body=b""):
    """(status, payload) for the API; every refusal has the form {"error", "field"}."""
    parts = urlsplit(url)
    if method == "GET" and parts.path == "/health":
        return 200, {"ok": True}
    if method == "GET" and parts.path == "/api/start":
        return 200, start()
    if method == "GET" and parts.path == "/api/ops":
        query = parse_qs(parts.query)
        try:
            age = int(query.get("max_age", ["90"])[0])
            idle = int(query.get("idle", ["30"])[0])
        except ValueError:
            return 422, {"error": "must be whole numbers", "field": "max_age"}
        if not 1 <= age <= 3650:
            return 422, {"error": "must be 1 to 3650 days", "field": "max_age"}
        if not 0 <= idle <= 100:
            return 422, {"error": "must be 0 to 100 percent", "field": "idle"}
        return 200, ops.report(age, idle / 100)
    if method == "POST" and parts.path in ("/api/access", "/api/access/fix", "/api/sql"):
        field = "sql" if parts.path == "/api/sql" else "grants"
        try:
            data = json.loads(body)
            text = data[field]
            assert isinstance(text, str)
        except (ValueError, KeyError, TypeError, AssertionError, RecursionError):
            return 422, {"error": "send JSON with this text field", "field": field}
        try:
            if parts.path == "/api/sql":
                return 200, sqlgate.check(str(data.get("task")), text)
            if parts.path == "/api/access/fix":
                return 200, {"grants": access.apply_fixes(text)}
            return 200, access.review(text)
        except (access.BadGrant, sqlgate.BadQuery) as error:
            return 422, {"error": str(error), "field": field}
    return 404, {"error": "not found", "field": "path"}


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def send(self, status, content, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def answer(self, body=b""):
        if self.command in ("GET", "HEAD") and urlsplit(self.path).path == "/":
            return self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        status, payload = handle("GET" if self.command == "HEAD" else self.command, self.path, body)
        self.send(status, json.dumps(payload).encode(), "application/json")

    def do_GET(self):
        self.answer()

    do_HEAD = do_GET

    def do_POST(self):
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            self.close_connection = True
            return self.send(413, b'{"error": "at most 20000 bytes", "field": "body"}', "application/json")
        self.answer(self.rfile.read(int(length)))


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()

"""Standard-library HTTP server: JSON API plus the static single-page UI. No third-party dependencies."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import audit, corpus, engine, evals

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000


class BadRequest(Exception):
    pass


def _stage(q: dict) -> int:
    try:
        st = int(q.get("stage", ["0"])[0])
    except ValueError as e:
        raise BadRequest("stage must be 0, 1 or 2") from e
    if st not in (0, 1, 2):
        raise BadRequest("stage must be 0, 1 or 2")
    return st


def _project(q: dict) -> str:
    p = q.get("project", ["data_center"])[0]
    if p not in corpus.PROJECT_TYPES:
        raise BadRequest("project must be one of " + ", ".join(corpus.PROJECT_TYPES))
    return p


@lru_cache(maxsize=32)
def _run(stage: int, project: str) -> str:
    return json.dumps(engine.run(stage, project))


def route(path: str, q: dict, body: bytes | None = None) -> tuple[int, dict | str]:
    if path == "/health":
        return 200, {"status": "ok"}
    if path == "/api/meta":
        return 200, {"stages": corpus.STAGES, "projects": corpus.PROJECT_TYPES,
                     "jurisdictions": {k: v["name"] for k, v in corpus.JURISDICTIONS.items()}}
    if path == "/api/run":
        return 200, json.loads(_run(_stage(q), _project(q)))
    if path == "/api/doc":
        d = engine.document(q.get("id", [""])[0], _stage(q))
        return (200, d) if d else (404, {"error": "unknown document"})
    if path == "/api/brief":
        j = q.get("jur", [""])[0]
        if j not in corpus.JURISDICTIONS:
            raise BadRequest("unknown jurisdiction")
        return 200, engine.brief(j, _project(q), _stage(q))
    if path == "/api/eval":
        return 200, evals.run()
    if path == "/api/audit/verify":
        if body is None:
            raise BadRequest("POST a JSON body {entries: [...]}")
        try:
            entries = json.loads(body)["entries"]
        except (ValueError, KeyError, TypeError) as e:
            raise BadRequest("body must be JSON with an entries list") from e
        if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
            raise BadRequest("entries must be a list of objects")
        return 200, audit.verify(entries)
    return 404, {"error": "not found"}


class Handler(BaseHTTPRequestHandler):
    server_version = "permit-watch"

    def log_message(self, *a):
        pass

    def _send(self, code: int, payload, ctype="application/json"):
        data = payload.encode() if isinstance(payload, str) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _handle(self, body=None):
        u = urlparse(self.path)
        if self.command == "GET" and not u.path.startswith(("/api", "/health")):
            f = STATIC / ("index.html" if u.path in ("/", "") else u.path.lstrip("/"))
            if f.is_file() and STATIC in f.resolve().parents:
                ctype = {"html": "text/html", "css": "text/css", "js": "text/javascript"}.get(f.suffix[1:], "text/plain")
                return self._send(200, f.read_text(encoding="utf-8"), ctype)
            return self._send(404, {"error": "not found"})
        try:
            code, payload = route(u.path, parse_qs(u.query), body)
        except BadRequest as e:
            code, payload = 400, {"error": str(e)}
        self._send(code, payload)

    def do_GET(self):
        self._handle()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._send(413, {"error": "body too large"})
        self._handle(self.rfile.read(n))


def serve(port: int | None = None) -> None:
    port = port or int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    serve()

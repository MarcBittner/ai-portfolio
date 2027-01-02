"""The web server: one page, the replay behind the button, and one trace to download."""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import replay, store

WEB = Path(__file__).parent / "web"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
TRACE = re.compile(r"/api/trace/([0-9]{1,5})\.otlp\.json")


def count_for(share: int) -> dict | None:
    """The saved result of the one run on the put-away days, for this share."""
    path = store.DATA / "result.json"
    if not path.exists():
        return None
    result = json.loads(path.read_text())
    per_20 = str(replay.SHARES[share])
    scores = replay.limits()[per_20]["simple"]["min_scores"]
    return {"date": result["date"], "min_scores": scores, **result["shares"][per_20]}


def make_server(port: int) -> ThreadingHTTPServer:
    db = store.load()
    replay.answer_key(db)
    one_at_a_time = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def send(self, status: int, body: bytes, kind: str, extra: dict | None = None):
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src data:")
            for name, value in (extra or {}).items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def json(self, status: int, data: dict):
            self.send(status, json.dumps(data).encode(), "application/json")

        def do_GET(self):
            path, _, query = self.path.partition("?")
            if path == "/health":
                self.json(200, {"status": "ok"})
            elif path in FILES:
                name, kind = FILES[path]
                self.send(200, (WEB / name).read_bytes(), kind)
            elif path == "/api/replay":
                share = {f"share={n}": n for n in replay.SHARES}.get(query)
                if share is None:
                    self.json(422, {"error": "share must be 20, 10, 4 or 1"})
                    return
                with one_at_a_time:
                    result = replay.run(db, replay.SHARES[share])
                del result["customer_times"]
                self.json(200, result | {"count": count_for(share)})
            elif found := TRACE.fullmatch(path):
                with one_at_a_time:
                    body = replay.trace_json(db, int(found[1]))
                if body is None:
                    self.json(404, {"error": "no such trace"})
                else:
                    self.send(200, body, "application/json", {"Content-Disposition": 'attachment; filename="trace.otlp.json"'})
            else:
                self.json(404, {"error": "not found"})

        do_HEAD = do_GET

    return ThreadingHTTPServer(("0.0.0.0", port), Handler)

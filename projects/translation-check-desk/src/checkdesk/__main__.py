import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import checks, data, desk

PAGE = Path(__file__).parent / "static" / "index.html"


def text(body: dict, name: str, limit: int = 200) -> str:
    v = body.get(name, "")
    if not isinstance(v, str) or len(v) > limit:
        raise desk.BadRequest(name, f"{name} must be text of at most {limit} characters")
    return v


def route(path: str, body: dict) -> dict:
    threshold, off = desk.settings(body.get("threshold", 0.85), body.get("off", list(checks.DEFAULT_OFF)))
    if path == "/api/queue":
        reader = desk.known(body.get("reader", "current"))
        return {"documents": desk.queue(reader, threshold, off), "checks": checks.CHECKS, "readers": {k: v["name"] for k, v in data.READERS.items()}}
    if path == "/api/approve":
        return desk.approve(text(body, "doc"), desk.known(body.get("reader", "current")), threshold, off,
                            body.get("edits", {}), body.get("confirms", {}), body.get("linguist", ""))
    if path == "/api/evaluate":
        return desk.evaluate(threshold, off)
    if path == "/api/try":
        lang = text(body, "lang", 20)
        if lang not in ("Korean", "Japanese", "Spanish", "French"):
            raise desk.BadRequest("lang", "lang must be Korean, Japanese, Spanish or French")
        source, out = text(body, "source"), text(body, "translation")
        kind = "date" if checks.source_date(source, lang) else "text"
        return {"kind": kind, "flags": checks.run(kind, lang, source, out, off=off)}
    raise LookupError


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def send(self, code: int, body: bytes, kind: str = "application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def reply(self, code: int, value: dict):
        self.send(code, json.dumps(value, ensure_ascii=False).encode())

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif path == "/health":
            self.reply(200, {"ok": True})
        else:
            self.reply(404, {"error": {"field": "path", "message": "not found"}})

    do_HEAD = do_GET

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= 20_000:
                raise desk.BadRequest("body", "body must be at most 20000 bytes")
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise desk.BadRequest("body", "body must be a JSON object")
            self.reply(200, route(self.path.split("?")[0], body))
        except desk.BadRequest as e:
            self.reply(400, {"error": {"field": e.field, "message": str(e)}})
        except ValueError:
            self.reply(400, {"error": {"field": "body", "message": "body must be JSON"}})
        except LookupError:
            self.reply(404, {"error": {"field": "path", "message": "not found"}})

    def log_message(self, *args):
        pass


def serve():
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    serve()

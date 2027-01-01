"""The web server. No sign-in and nothing kept: a visitor's answers travel with every request."""
import gzip
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import count, engine
from .read import KIND_NAMES, PROPERTY_NAMES

STATIC = Path(__file__).parent / "static"
PAGES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
MAX_BODY, MAX_ANSWERS, MAX_TEXT = 40_000, 400, 120
_running = threading.Semaphore(3)  # each run holds the lists in memory


def work(answers: dict) -> dict:
    started = time.perf_counter()
    lists, relabel = engine.load()
    first = engine.run(lists, relabel=relabel)
    result = engine.run(lists, answers, relabel) if answers else first
    result["settle"] = count.to_settle(first["questions"])
    result["count"] = count.count(lists, relabel)
    worth = [q for q in result["questions"] if q["money"] or q["answer"]]
    result["without_money"] = len(result["questions"]) - len(worth)
    result["questions"] = worth
    result["products_without_saving"] = sum(not p["saved"] for p in result["products"])
    result["products"] = [p for p in result["products"] if p["saved"]]
    result["ms"] = round((time.perf_counter() - started) * 1000)
    return result


def workings() -> dict:
    return {
        "sql": [{"name": f"{n}.sql", "text": engine.sql(n)} for n in ("pieces", "join", "purchase", "totals")],
        "kinds": sorted(KIND_NAMES.values()), "properties": list(PROPERTY_NAMES.values())[:-1],
        "limits": {"price": engine.PRICE_RATIO, "unsaid": engine.MOST_UNSAID, "nearest": engine.BEST},
    }


def answers_from(body: bytes) -> dict:
    sent = json.loads(body or b"{}")
    answers = sent.get("answers", {}) if isinstance(sent, dict) else None
    if not isinstance(answers, dict) or len(answers) > MAX_ANSWERS or not all(
            isinstance(v, str) and len(k) <= MAX_TEXT and len(v) <= MAX_TEXT for k, v in answers.items()):
        raise TypeError
    return answers


class Handler(BaseHTTPRequestHandler):
    server_version = "shelfcheck"
    sys_version = ""
    timeout = 20

    def send(self, status: int, body: bytes, kind: str) -> None:
        packed = len(body) > 2000 and "gzip" in self.headers.get("Accept-Encoding", "")
        body = gzip.compress(body, 5) if packed else body
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if packed:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def reply(self, status: int, data) -> None:
        self.send(status, json.dumps(data, separators=(",", ":")).encode(), "application/json")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in PAGES:
            name, kind = PAGES[path]
            self.send(200, (STATIC / name).read_bytes(), kind)
        elif path == "/health":
            self.reply(200, {"ok": True})
        elif path == "/api/workings":
            self.reply(200, workings())
        else:
            self.reply(404, {"error": "There is nothing at this address."})

    do_HEAD = do_GET

    def do_POST(self):
        if self.path.split("?")[0] != "/api/run":
            return self.reply(404, {"error": "There is nothing at this address."})
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return self.reply(413, {"error": "That request is too large."})
        try:
            answers = answers_from(self.rfile.read(int(length)))
        except (ValueError, TypeError, RecursionError):
            return self.reply(400, {"error": "The answers could not be read."})
        if not _running.acquire(timeout=20):
            return self.reply(503, {"error": "The demo is busy. Press again in a few seconds."})
        try:
            result = work(answers)
        except ValueError as refused:
            return self.reply(409, {"error": str(refused)})
        finally:
            _running.release()
        self.reply(200, result)

    def log_message(self, form, *args):
        pass


def serve() -> None:
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()

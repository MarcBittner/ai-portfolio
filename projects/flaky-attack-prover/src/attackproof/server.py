"""The page and three requests, from the standard library. Nothing a visitor sends is kept."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import note, proof, report
from .shop import FIXES, ITEM, ORDER_ID, PRICE_CENTS, RULE

PAGE = Path(__file__).with_name("static") / "index.html"
MAX_BODY = 100
BUSY = threading.Semaphore(2)  # a proof takes a moment of one core; more at once would only queue anyway


def start():
    return {"order": ORDER_ID, "item": ITEM, "price": PRICE_CENTS // 100, "rule": RULE, "question": note.QUESTION,
            "lines": list(note.LINES), "held": proof.held_count()}


class Handler(BaseHTTPRequestHandler):
    server_version = "attackproof"
    sys_version = ""
    timeout = 15

    def send(self, status, body, kind="application/json", extra=()):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for key, value in extra:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/":
            self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/health":
            self.send(200, {"ok": True})
        elif url.path == "/api/start":
            self.send(200, start())
        elif url.path == "/api/test":
            query = parse_qs(url.query)
            fix = query.get("fix", [""])[0]
            if set(query) != {"fix"} or fix not in FIXES:
                return self.send(422, {"error": "fix must be A, B or C"})
            with BUSY:
                text = report.test_file(proof.page("A"), fix)
            self.send(200, text.encode(), "text/x-python; charset=utf-8",
                      [("Content-Disposition", f'attachment; filename="{report.TEST_NAME}"')])
        else:
            self.send(404, {"error": "no such page"})

    def do_POST(self):
        if urlsplit(self.path).path != "/api/prove":
            return self.send(404, {"error": "no such page"})
        try:
            length = int(self.headers.get("Content-Length", ""))
            if not 0 < length <= MAX_BODY:
                raise ValueError
            body = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError):
            return self.send(422, {"error": "send {\"fix\": \"A\"}, B or C"})
        if not isinstance(body, dict) or set(body) != {"fix"} or body["fix"] not in FIXES:
            return self.send(422, {"error": "send {\"fix\": \"A\"}, B or C"})
        with BUSY:
            result = proof.page(body["fix"])
        result["test"] = report.test_file(result, body["fix"])
        self.send(200, result)


def serve(port, host="0.0.0.0"):
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.serve_forever()

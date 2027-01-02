"""Serves the page and the three reports. Nothing a visitor sends is kept."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import library, report, run

PAGE = (Path(__file__).parent / "web" / "index.html").read_bytes()
MAX_BODY = 100


def start_data():
    counted = json.loads((run.DATA / "coverage.json").read_text())
    return {"library": library.NAME, "rules": report.RULES,
            "repairs": [{"key": k, "name": n, "what": w} for k, (n, w) in report.REPAIRS.items()],
            "situations": [{"should": "refuse" if s["side"] == "no" else "answer", "reason": s["reason"],
                            "signed_in": s["signed_in"], "wordings": list(s["wordings"].values())}
                           for s in run.load_questions()],
            "counted": counted}


class Handler(BaseHTTPRequestHandler):
    server_version = "report"
    sys_version = ""
    timeout = 10

    def _send(self, status, body, kind="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif path == "/health":
            self._send(200, {"ok": True})
        elif path == "/api/start":
            self._send(200, start_data())
        else:
            self._send(404, {"error": "There is nothing at this address."})

    do_HEAD = do_GET

    def do_POST(self):
        if self.path != "/api/report":
            self._send(404, {"error": "There is nothing at this address."})
            return
        repair = None
        length = self.headers.get("Content-Length", "")
        if length.isascii() and length.isdigit() and int(length) <= MAX_BODY:
            try:
                sent = json.loads(self.rfile.read(int(length)))
            except (ValueError, RecursionError):
                sent = None
            if isinstance(sent, dict) and list(sent) == ["repair"] and sent["repair"] in run.REPAIRS:
                repair = sent["repair"]
        if repair is None:
            self.close_connection = True
            self._send(422, {"error": "Send one of the three settings: " + ", ".join(run.REPAIRS) + "."})
            return
        self._send(200, report.cached(repair))

    def log_message(self, *_):
        pass


def serve(port=None):
    server = ThreadingHTTPServer(("0.0.0.0", port if port is not None else int(os.environ.get("PORT", "8080"))),
                                 Handler)
    server.daemon_threads = True
    return server

"""Stdlib HTTP server: JSON API plus the single-page UI. No third-party dependencies."""

from __future__ import annotations

import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .state import Store

STATIC = Path(__file__).parent / "static"
STORE = Store()
SID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
LOCKS: dict[str, threading.Lock] = {}
ROUTE = re.compile(r"^/api/ticket/(T-\d{4})(?:/(triage|action|console|reply|draft|feedback))?$")


def handle(method: str, path: str, sid: str, body: dict) -> tuple[int, dict]:
    if not SID.match(sid or ""):
        sid = "anonymous-session"
    sess = STORE.get(sid)
    lock = LOCKS.setdefault(sid, threading.Lock())
    with lock:
        if path == "/health":
            return 200, {"ok": True}
        if path == "/api/state" and method == "GET":
            return 200, sess.state()
        if path == "/api/reset" and method == "POST":
            return 200, STORE.reset(sid).state()
        if path == "/api/handoff" and method == "GET":
            return 200, sess.handoff()
        m = ROUTE.match(path)
        if not m or m.group(1) not in sess.tickets:
            return 404, {"error": "not found"}
        tid, op = m.group(1), m.group(2)
        if op is None and method == "GET":
            return 200, sess.view(tid)
        if method != "POST":
            return 405, {"error": "method not allowed"}
        try:
            if op == "triage":
                return 200, sess.run_triage(tid)
            if op == "action":
                return 200, sess.do_action(tid, str(body.get("action", "")))
            if op == "console":
                return 200, sess.console(tid, str(body.get("command", ""))[:300])
            if op == "draft":
                out = sess.draft_reply(tid)
                return (409 if "error" in out else 200), out
            if op == "reply":
                out = sess.submit_reply(tid, str(body.get("text", "")), bool(body.get("approve")))
                return (409 if "error" in out else 200), out
            if op == "feedback":
                out = sess.relay_feedback(tid)
                return (409 if "error" in out else 200), out
        except KeyError:
            return 400, {"error": "unknown action"}
    return 404, {"error": "not found"}


class Handler(BaseHTTPRequestHandler):
    server_version = "oncall-desk"

    def _send(self, code: int, payload: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, method: str):
        path = self.path.split("?")[0]
        body = {}
        if method == "POST":
            n = min(int(self.headers.get("Content-Length") or 0), 20000)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._send(400, b'{"error":"bad json"}', "application/json")
        code, out = handle(method, path, self.headers.get("X-Session", ""), body)
        self._send(code, json.dumps(out).encode(), "application/json")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/health" or path.startswith("/api/"):
            return self._json("GET")
        self._send(404, b'{"error":"not found"}', "application/json")

    def do_POST(self):
        self._json("POST")

    def log_message(self, *a):
        pass


def main():
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()

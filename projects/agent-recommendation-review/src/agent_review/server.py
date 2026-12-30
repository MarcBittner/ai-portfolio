import json
import re
import secrets
import threading
from collections import OrderedDict
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import core

STATIC = Path(__file__).parent / "static"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/app.css": ("app.css", "text/css")}
MAX_SESSIONS = 500
MAX_BODY = 4096


def make_server(host, port):
    sessions, lock = OrderedDict(), threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def log_message(self, *a):
            pass

        def send(self, status, body, ctype="application/json", cookie=None):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "private, no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src data:; style-src 'self' 'unsafe-inline'")
            if cookie:
                self.send_header("Set-Cookie", f"sid={cookie}; Path=/; HttpOnly; SameSite=Lax")
            self.end_headers()
            self.wfile.write(data)

        def session(self):
            try:
                c = SimpleCookie(self.headers.get("Cookie", ""))
                sid = c["sid"].value if "sid" in c else ""
            except CookieError:
                sid = ""
            fresh = None
            if not re.fullmatch(r"[0-9a-f]{32}", sid):
                sid = fresh = secrets.token_hex(16)
            s = sessions.pop(sid, None) or core.Session()
            sessions[sid] = s
            while len(sessions) > MAX_SESSIONS:
                sessions.popitem(last=False)
            return s, fresh

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in FILES:
                name, ctype = FILES[path]
                return self.send(200, (STATIC / name).read_bytes(), ctype)
            if path == "/health":
                return self.send(200, {"ok": True})
            if path == "/api/state":
                with lock:
                    s, fresh = self.session()
                    return self.send(200, s.state(), cookie=fresh)
            self.send(404, {"error": "Not found.", "field": ""})

        def body(self):
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if not 0 <= n <= MAX_BODY:
                    raise ValueError
                b = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(b, dict):
                    raise ValueError
            except (ValueError, RecursionError):
                raise core.Refused("Send a small JSON object.", "body") from None
            return b

        def do_POST(self):
            # JSON only, so another site's form cannot act for a visitor.
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.send(415, {"error": "Send JSON.", "field": "body"})
            m = re.fullmatch(r"/api/rec/(\w+)/(decide|reopen|look|open|ask)", self.path)
            if not m and self.path != "/api/reset":
                return self.send(404, {"error": "Not found.", "field": ""})
            fresh = None
            try:
                b = self.body()
                with lock:
                    s, fresh = self.session()
                    out = {}
                    if not m:
                        s.reset()
                    else:
                        rid, verb = m.groups()
                        if verb == "decide":
                            out = s.decide(rid, b)
                        elif verb == "reopen":
                            s.reopen(rid)
                        elif verb == "look":
                            s.look(rid)
                        elif verb == "open":
                            s.open_evidence(rid, core.text(b, "evidence"))
                        else:
                            r, q = core.rec(rid), core.text(b, "question")
                            if not q:
                                raise core.Refused("Type a question.", "question")
                            out = core.answer(r, q)
                self.send(200, out, cookie=fresh)
            except core.Refused as e:
                self.send(e.status, {"error": str(e), "field": e.field}, cookie=fresh)

    return ThreadingHTTPServer((host, port), Handler)

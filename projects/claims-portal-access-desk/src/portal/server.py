"""Standard-library HTTP server: one in-memory portal per visitor, pages rendered from Liquid."""
import datetime as dt
import json
import os
import re
import secrets
import threading
from collections import OrderedDict
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import model
from .liquid import render

HERE = Path(__file__).parent
TEMPLATES = {p.stem: p.read_text(encoding="utf-8") for p in (HERE / "templates").glob("*.liquid")}
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
MAX_SESSIONS = 300
MAX_BODY = 1_500_000
SESSIONS = OrderedDict()
LOCK = threading.Lock()


def session(sid):
    if sid not in SESSIONS:
        sid = secrets.token_urlsafe(18)
        SESSIONS[sid] = model.new_state()
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    SESSIONS.move_to_end(sid)
    return sid, SESSIONS[sid]


def page(state, name, cid=None, check=False):
    user = state["user"]
    who = model.USERS[user]
    ctx = {"user": who, "staff": who["role"] in model.STAFF, "types": model.TYPES, "today": model.today().isoformat(), "week_ago": (model.today() - dt.timedelta(days=7)).isoformat()}
    ctx["can_create"] = user != "anon" and model.allowed(state, user, "claim", "create", {"owner": user, "account": who["account"]})
    if name == "claims":
        ctx["claims"] = model.readable(state, "claim", state["claims"])
    elif name == "claim":
        claim = model.find_claim(state, cid)
        for key, table, rows in (("documents", "document", state["documents"]), ("notes", "note", state["notes"])):
            ctx[key] = model.readable(state, table, [r for r in rows if r["claim"] == cid])
        ctx["claim"] = claim
        ctx["can_upload"] = claim["status"] not in ("Approved", "Denied") and model.allowed(state, user, "document", "create", claim)
        ctx["next"] = model.NEXT[claim["status"]]
        ctx["flow"] = [f for f in state["flow"] if f["claim"] == cid]
    elif name == "permissions":
        ctx["scopes"] = model.SCOPES
        ctx["grid"] = [{"role": r, "tables": [{"table": t, "label": label, "privs": [{"priv": p, "scope": state["permissions"][r][t][p]} for p in model.PRIVS]} for t, label in model.TABLES.items()]} for r in model.ROLES]
        ctx["check"] = model.permission_check(state) if check else None
    elif name == "activity":
        ctx["access"] = state["access"]
        ctx["flow"] = [f for f in state["flow"] if model.allowed(state, user, "claim", "read", f)]
    elif name != "new":
        raise model.Refused("No such page.", status=404)
    return {"page": name, "id": cid, "user": user, "html": render(TEMPLATES[name], ctx), "liquid": TEMPLATES[name]}


def handle(state, method, path, query, body):
    if method == "GET" and path == "/api/view":
        return page(state, query.get("page", "claims"), query.get("id"), query.get("check") == "1")
    if method != "POST":
        raise model.Refused("Not found.", status=404)
    if path == "/api/signin":
        if body.get("user") not in model.USERS:
            raise model.Refused("Unknown person.", "user")
        state["user"] = body["user"]
        return {"ok": True}
    if path == "/api/reset":
        state.clear()
        state.update(model.new_state())
        return {"ok": True}
    if path == "/api/claims":
        return {"id": model.submit_claim(state, body)["id"]}
    m = re.fullmatch(r"/api/claims/(CLM-\d{1,6})/(documents|status)", path)
    if m:
        (model.upload if m[2] == "documents" else model.set_status)(state, m[1], body)
        return {"ok": True}
    if path == "/api/permissions":
        if body.get("restore") is True:
            state["permissions"] = model.baseline()
        else:
            model.set_permission(state, body)
        return {"ok": True}
    raise model.Refused("Not found.", status=404)


class Handler(BaseHTTPRequestHandler):
    server_version = "portal"
    sys_version = ""
    timeout = 20

    def log_message(self, *args):
        pass

    def send(self, status, data, kind, cookie=None):
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if cookie:
            self.send_header("Set-Cookie", f"portal={cookie}; Path=/; HttpOnly; SameSite=Lax")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def reply(self, status, obj, cookie=None):
        self.send(status, json.dumps(obj).encode(), "application/json", cookie)

    def serve(self, method):
        url = urlsplit(self.path)
        if method == "GET" and url.path == "/health":
            return self.reply(200, {"ok": True})
        if method == "GET" and url.path in STATIC:
            name, kind = STATIC[url.path]
            return self.send(200, (HERE / "static" / name).read_bytes(), kind)
        body = {}
        if method == "POST":
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                self.close_connection = True
                return self.reply(413, {"error": "The request is too large. Files are limited to 1 MB.", "field": "file"})
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self.reply(415, {"error": "Send JSON."})
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, RecursionError):
                body = None
            if not isinstance(body, dict):
                return self.reply(400, {"error": "Send a JSON object."})
        try:
            jar = SimpleCookie(self.headers.get("Cookie", ""))
        except CookieError:
            jar = {}
        old = jar["portal"].value if "portal" in jar else ""
        with LOCK:
            sid, state = session(old)
            try:
                status, out = 200, handle(state, method, url.path, {k: v[0] for k, v in parse_qs(url.query).items()}, body)
            except model.Refused as e:
                status, out = e.status, {"error": str(e), "field": e.field}
        self.reply(status, out, sid if sid != old else None)

    def do_GET(self):
        self.serve("GET")

    def do_HEAD(self):
        self.command = "HEAD"
        self.serve("GET")

    def do_POST(self):
        self.serve("POST")


def main():
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    main()

"""The web server: one page, a few routes, one copy of the clinic for each visitor. Nothing is written to disk."""
import json
import secrets
import threading
from collections import OrderedDict
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import count, export
from .closing import Office, Refused
from .words import clock, day

PAGE = (Path(__file__).parent / "static" / "index.html").read_bytes()
MAX_VISITORS, MAX_BODY = 300, 1000
visitors: OrderedDict = OrderedDict()
lock = threading.Lock()


def office_of(token: str) -> Office:
    """Called with the lock held. The oldest copy goes when there are too many."""
    if token not in visitors:
        visitors[token] = Office()
    visitors.move_to_end(token)
    while len(visitors) > MAX_VISITORS:
        visitors.popitem(last=False)
    return visitors[token]


def state(office: Office, who: str) -> dict:
    office._person(who)
    leavers = [{"id": p["id"], "name": p["name"], "team": p["team"]}
               for p in office.files.roster.values() if p["last_day"]]
    done = who in office.offboarded
    rows = office.rows(who) if done else []
    for r in rows:
        if "login" in r and r["word"] != "closed":
            r["options"] = [{k: o[k] for k in ("id", "label", "line", "within_limit")}
                            for o in office.options(who, r["login"])]
    review = {"ready": False, "why": "", "head": []}
    if done:
        try:
            review.update(ready=True, head=export.build(office, who).splitlines()[:3])
        except export.Incomplete as e:
            review["why"] = str(e)
    result = count.run()
    return {"who": who, "leavers": leavers, "done": done, "rows": rows, "review": review,
            "today": f"{office.now:%A}, {day(office.now)}", "clock": clock(office.now),
            "limit": office.files.clinic["close_within_hours"],
            "count": {k: result[k] for k in ("line", "still_known", "pairs", "usual", "history")}}


class Handler(BaseHTTPRequestHandler):
    server_version = "whoknows"
    sys_version = ""
    timeout = 20

    def log_message(self, *args):
        pass

    def _send(self, status: int, body: bytes, kind: str, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data, headers=()):
        self._send(status, json.dumps(data).encode(), "application/json", headers)

    def _token(self) -> tuple[str, list]:
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("wk")
        except CookieError:
            cookie = None
        if cookie and cookie.value in visitors:
            return cookie.value, []
        token = secrets.token_urlsafe(18)
        return token, [("Set-Cookie", f"wk={token}; Path=/; HttpOnly; SameSite=Lax")]

    def do_GET(self):
        url = urlsplit(self.path)
        who = parse_qs(url.query).get("who", ["p01"])[0]
        if url.path == "/health":
            return self._json(200, {"ok": True})
        if url.path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if url.path == "/api/count":
            return self._json(200, count.run())
        if url.path not in ("/api/state", "/api/export.csv"):
            return self._json(404, {"error": "There is nothing at this address."})
        try:
            with lock:
                token, cookie = self._token()
                office = office_of(token)
                if url.path == "/api/state":
                    return self._json(200, state(office, who), cookie)
                text = export.build(office, who)
            name = f"access-review-{office.now:%Y-%m-%d}.csv"
            return self._send(200, text.encode(), "text/csv; charset=utf-8",
                              [("Content-Disposition", f'attachment; filename="{name}"'), *cookie])
        except (Refused, export.Incomplete) as e:
            return self._json(409, {"error": str(e)})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in ("/api/offboard", "/api/choose", "/api/reset"):
            return self._json(404, {"error": "There is nothing at this address."})
        # a form on another site cannot send this content type without being asked first
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self._json(415, {"error": "Send JSON."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= MAX_BODY:
                return self._json(413, {"error": "Too long."})
            body = json.loads(self.rfile.read(length) or b"{}")
            who = str(body.get("who", "p01"))
            login, choice = str(body.get("login", "")), str(body.get("choice", ""))
        except (ValueError, AttributeError, RecursionError):
            return self._json(400, {"error": "That is not a request this page sends."})
        try:
            with lock:
                token, cookie = self._token()
                if path == "/api/reset":
                    visitors.pop(token, None)
                office = office_of(token)
                if path == "/api/offboard":
                    office.offboard(who)
                elif path == "/api/choose":
                    office.choose(who, login, choice)
                return self._json(200, state(office, who), cookie)
        except Refused as e:
            return self._json(409, {"error": str(e)})


def make_server(port: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    count.run()
    return ThreadingHTTPServer((host, port), Handler)

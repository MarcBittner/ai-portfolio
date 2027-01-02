"""The web server: standard library only, each visitor's state kept in memory."""

import html
import json
import re
import secrets
import threading
from collections import OrderedDict
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import change, hall, sample, view

WEB = Path(__file__).with_name("web")
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
BODY_LIMIT, VISITORS = 4096, 500
sessions, lock = OrderedDict(), threading.Lock()


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def payload(state):
    counted = sample.count()
    return {
        "choice": state["choice"],
        "cabinets": hall.CABINETS,
        "result": view.result(state),
        "approved": (change.approved(state) or {}).get("number"),
        "signers": change.SIGNERS,
        "today": {"cabinet": hall.TODAY, "rows": view.today_rows()},
        "count": {"text": view.count_text(counted), **view.count_detail(counted)},
    }


def print_page(state, request):
    e = html.escape
    shown = view.result(state | {"current": request["number"]})
    cab = request["figures"]

    def table(head, rows):
        body = "".join("<tr>" + "".join(f"<td>{e(str(x))}</td>" for x in r) + "</tr>" for r in rows)
        return (f"<div class=scroll><table><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr>{body}"
                "</table></div>")

    status = request["status"] + (f": {request['reason']}" if request["reason"] else "")
    sites_html = "".join(
        f"<h3>{e(s['site'])}: {e(s['verdict'])}, {e(s['holds'])}</h3><p>{e(s['state'])} "
        + " ".join(e(f"{k}: {v}") for k, v in s["facts"]) + " " + " ".join(map(e, s["text"]))
        + f" {e(s['water'])}</p>" for s in shown["sites"])
    return (
        "<!doctype html><html lang=en><meta charset=utf-8>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        f"<title>Change request {request['number']}</title><link rel=stylesheet href=/style.css>"
        f"<main class=print><h1>Change request {request['number']}: standard hall, revision 7 to 8</h1>"
        f"<p>{e(shown['headline'])}</p>"
        f"<p>Cabinet {request['choice']}: {cab['kw']} kW, {cab['water_share']:.0%} of the heat into water, "
        f"water up to {cab['max_water_c']} C, {cab['kg']:,} kg.</p>"
        f"<p>Drawn up by {e(request['drawn_by'])}, {shown['request']['date_text']}. Status: {e(status)}.</p>"
        + table(["Equipment", "Hall needs", "Revision 7", "Result", "New size"],
                [[r["name"], r["need"], r["has"], r["word"], r["new"]] for r in shown["types"]])
        + "<h2>Sums</h2>"
        + "".join(f"<h3>{e(r['name'])}</h3><p>{'<br>'.join(map(e, r['sum']))}</p>" for r in shown["types"])
        + "<h2>Sites</h2>" + sites_html
        + f"<p class=finger>Fingerprint {request['fingerprint']}</p>"
        "<p>Made-up hall, sites and equipment. Not an engineering document: a licensed engineer checks and "
        "signs a real one.</p><button id=print>Print</button> <a href=/>Back</a></main>"
        "<script src=/app.js></script></html>")


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version, timeout = "hallstd", "", 20

    def log_message(self, fmt, *args):
        pass

    def send(self, status, body, kind="application/json", extra=()):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.new_cookie:
            self.send_header("Set-Cookie", f"visit={self.new_cookie}; Path=/; HttpOnly; SameSite=Lax")
        for header in extra:
            self.send_header(*header)
        self.end_headers()
        self.wfile.write(data)

    def state(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except CookieError:
            cookie.clear()
        key = cookie["visit"].value if "visit" in cookie else ""
        if key not in sessions:
            # Nothing is stored until a visitor changes something.
            if self.command != "POST":
                return change.fresh()
            key = self.new_cookie = secrets.token_urlsafe(18)
            sessions[key] = change.fresh()
            while len(sessions) > VISITORS:
                sessions.popitem(last=False)
        sessions.move_to_end(key)
        return sessions[key]

    def do_GET(self):
        self.handle_request(self.get)

    def do_POST(self):
        self.handle_request(self.post)

    def handle_request(self, action):
        self.new_cookie = None
        try:
            try:
                path = urlsplit(self.path).path
            except ValueError:
                raise Problem(404, "Nothing here.") from None
            action(path)
        except Problem as problem:
            self.close_connection = True
            self.send(problem.status, {"error": str(problem)})

    def get(self, path):
        if path == "/health":
            return self.send(200, {"ok": True})
        if path in FILES:
            name, kind = FILES[path]
            return self.send(200, (WEB / name).read_text(), kind)
        with lock:
            reply = self.read(path)
        self.send(200, *reply)

    def read(self, path):
        state = self.state()
        if path == "/api/state":
            return json.dumps(payload(state)), "application/json"
        match = re.fullmatch(r"/request/(CR-\d{3})(\.csv)?", path)
        found = match and change.find(state, match[1])
        if not found:
            raise Problem(404, "Nothing here. Check the hall first.")
        if match[2]:
            attach = ("Content-Disposition", f"attachment; filename={found['number']}-equipment.csv")
            return view.equipment_csv(found), "text/csv", [attach]
        return print_page(state, found), "text/html"

    def post(self, path):
        if path not in ("/api/check", "/api/decide", "/api/reset"):
            raise Problem(404, "Nothing here.")
        length = self.headers.get("Content-Length", "0")
        if not length.isdigit() or int(length) > BODY_LIMIT:
            raise Problem(413, "That request is too large.")
        # A form on another site cannot send this content type without a preflight.
        if self.headers.get_content_type() != "application/json":
            raise Problem(415, "Send JSON.")
        try:
            body = json.loads(self.rfile.read(int(length)) or b"{}")
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict):
            raise Problem(422, "Send a JSON object.")
        with lock:
            state = self.state()
            try:
                if path == "/api/check":
                    choice = body.get("cabinet")
                    if not isinstance(choice, str) or choice not in hall.CABINETS:
                        raise Problem(422, "Choose cabinet A, B or C.")
                    change.draw_up(state, choice)
                elif path == "/api/decide":
                    change.decide(state, body)
                else:
                    state.clear()
                    state.update(change.fresh())
            except change.Refused as refusal:
                raise Problem(409, str(refusal)) from None
            reply = json.dumps(payload(state))
        self.send(200, reply)


def make_server(port):
    return ThreadingHTTPServer(("0.0.0.0", port), Handler)

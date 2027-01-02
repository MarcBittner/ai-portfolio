"""The web page and its few routes. Each visitor's choices live in memory; nothing is written to disk."""

import json
import os
import re
import secrets
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import date
from functools import cache
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import folder, history, measure, reading, request, schedule
from .assumptions import ASSUMED
from .rules import day

WEB = Path(__file__).parent / "web"
TODAY = date(2027, 1, 4)
MAX_VISITORS = 200
MAX_BODY = 2048
PAGES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}


@dataclass
class Visitor:
    checked: bool = False
    choice: str = "A"
    struck: set = field(default_factory=set)
    approved: str | None = None


class Store:
    def __init__(self):
        self.visitors = OrderedDict()
        self.lock = threading.Lock()

    def get(self, key):
        visitor = self.visitors.pop(key, None) or Visitor()
        self.visitors[key] = visitor
        while len(self.visitors) > MAX_VISITORS:
            self.visitors.popitem(last=False)
        return visitor


@cache
def shown():
    return folder.load(folder.SHOWN)


@cache
def past():
    return history.deals()


@cache
def outcome(choice):
    return schedule.work_out(shown(), reading.RecordedReader().read(shown()), choice, past(), TODAY)


@cache
def strip():
    return schedule.strip(past())


@cache
def figures():
    return {c: schedule.summary(past(), c) for c in schedule.CHOICES}


@cache
def earlier_with_c():
    rank = schedule.order(schedule.typical(past()))
    return sum(schedule.replay(d, "C", rank=rank).closed < schedule.replay(d, "B", rank=rank).closed for d in past())


def verdict():
    all_ = figures().values()
    fewest_days, fewest_asks = min(f.days for f in all_), min(f.for_nothing for f in all_)
    winners = [f.choice for f in all_ if f.days == fewest_days and f.for_nothing == fewest_asks]
    if winners:
        return f"Choice {winners[0]} is best on both."
    return "No choice wins on both: asking early closes sooner and asks the client for more that would have come anyway."


def strip_view():
    s = strip()
    if s.longest.number == s.holding.number:
        note = [(f"The longest step is also what holds the closing: {s.longest.name}, {s.longest.days} days. "
                 f"Without it a typical deal closes {s.holding.saved} days earlier.")]
    else:
        note = [(f"Longest step: {s.longest.name}, {s.longest.days} days. It runs beside others; without it a "
                 f"typical deal closes only {s.longest.saved} days earlier."),
                (f"What holds the closing: {s.holding.name}. Without it a typical deal closes "
                 f"{s.holding.saved} days earlier.")]
    return {"steps": [{"name": x.name, "days": x.days, "saved": x.saved, "holds": x.number == s.holding.number}
                      for x in s.steps], "note": note}


def request_view(visitor):
    out = outcome(visitor.choice)
    asked = [i for i in out.result.items if i.key not in visitor.struck]
    body = request.text(asked, out.closing, out.planned)
    return asked, body, request.text_id(body)


def view(visitor):
    base = {"checked": visitor.checked, "choice": visitor.choice, "choices": schedule.CHOICES,
            "today": day(TODAY), "paper_count": shown().count(),
            "page_count": sum(len(p.pages) for p in shown().papers.values()), "deals": len(past()),
            "lead": request.LEAD, "client": request.CLIENT}
    if not visitor.checked:
        return base
    out = outcome(visitor.choice)
    asked, body, ident = request_view(visitor)
    items = []
    for item in out.result.items:
        question = out.questions.get(item.paper)
        items.append({"key": item.key, "name": folder.NAMES.get(item.paper, item.paper), "paper": item.paper,
                      "sentence": item.sentence, "source": request.source(item), "out": item.key in visitor.struck,
                      "refs": [{"doc": r.doc, "page": r.page, "quote": r.quote} for r in item.refs]})
        if question:
            items[-1]["asked"] = day(date.fromordinal(TODAY.toordinal() + question.asked_on - out_start()))
    counts = figures()
    return base | {
        "closing": day(out.closing), "planned": day(out.planned), "count": len(asked), "items": items,
        "unread": [u.text for u in out.result.unread], "rounds": out.rounds, "strip": strip_view(),
        "figures": {c: {"days": f.days, "for_nothing": f.for_nothing, "questions": f.questions}
                    for c, f in counts.items()},
        "verdict": verdict(), "earlier_with_c": earlier_with_c(),
        "request": {"id": ident, "text": body},
        "approval": {"by": request.LEAD} if visitor.approved == ident else None,
        "approval_lapsed": visitor.approved is not None and visitor.approved != ident,
    }


def out_start():
    """Days from signing to the day on the page."""
    signed = next(r.value for r in reading.RecordedReader().read(shown()) if r.field == "signed_on")
    return (TODAY - date.fromisoformat(signed)).days


def papers_view():
    return {kind: {"name": folder.NAMES[kind], "pages": paper.pages} for kind, paper in shown().papers.items()}


class Refused(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


def act(path, body, visitor):
    if path == "/api/check":
        visitor.checked = True
        return
    if path == "/api/reset":
        visitor.__init__()
        return
    if not visitor.checked:
        raise Refused(409, "Check the papers first.")
    if path == "/api/choice":
        choice = body.get("choice")
        if choice not in tuple(schedule.CHOICES):
            raise Refused(422, "Pick A, B or C.")
        visitor.choice = choice
    elif path == "/api/strike":
        key = body.get("key")
        if key not in [i.key for i in outcome(visitor.choice).result.items]:
            raise Refused(422, "No such item.")
        (visitor.struck.add if body.get("out") is True else visitor.struck.discard)(key)
    elif path == "/api/approve":
        _, text, ident = request_view(visitor)
        if not text:
            raise Refused(409, "There is nothing left to ask for.")
        if body.get("text_id") != ident:
            raise Refused(409, "The text has changed since you read it. Read it again, then approve.")
        visitor.approved = ident


ACTIONS = {"/api/check", "/api/reset", "/api/choice", "/api/strike", "/api/approve"}


class Handler(BaseHTTPRequestHandler):
    timeout = 15
    server_version = "closingcheck"
    sys_version = ""

    def log_message(self, *args):
        pass

    def send(self, status, data, kind="application/json", cookie=None):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        if cookie:
            self.send_header("Set-Cookie", f"visitor={cookie}; Path=/; HttpOnly; SameSite=Lax")
        self.end_headers()
        self.wfile.write(data)

    def visitor_key(self):
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except CookieError:
            jar = SimpleCookie()
        value = jar["visitor"].value if "visitor" in jar else ""
        if re.fullmatch(r"[A-Za-z0-9_-]{16,64}", value):
            return value, None
        value = secrets.token_urlsafe(18)
        return value, value

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return self.send(200, {"ok": True})
        if path in PAGES:
            name, kind = PAGES[path]
            return self.send(200, (WEB / name).read_bytes(), kind)
        if path == "/api/papers":
            return self.send(200, papers_view())
        if path == "/api/measure":
            return self.send(200, measure.report() | {"assumed": ASSUMED})
        if path == "/api/state":
            key, cookie = self.visitor_key()
            store = self.server.store
            with store.lock:
                return self.send(200, view(store.get(key)), cookie=cookie)
        return self.send(404, {"error": "Not found."})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            if 0 < length <= 65536:
                self.rfile.read(length)
            return self.send(413, {"error": "That request is too long."})
        raw = self.rfile.read(length)
        if path not in ACTIONS:
            return self.send(404, {"error": "Not found."})
        try:
            body = json.loads(raw or b"{}")
            if not isinstance(body, dict):
                raise TypeError
        except (ValueError, TypeError, RecursionError):
            return self.send(422, {"error": "The request could not be understood."})
        key, cookie = self.visitor_key()
        store = self.server.store
        with store.lock:
            visitor = store.get(key)
            try:
                act(path, body, visitor)
            except Refused as refused:
                return self.send(refused.status, {"error": refused.message}, cookie=cookie)
            answer = view(visitor)
        return self.send(200, answer, cookie=cookie)


def make(address):
    server = ThreadingHTTPServer(address, Handler)
    server.store = Store()
    return server


def serve():
    port = int(os.environ.get("PORT") or 8080)
    print(f"listening on {port}", flush=True)
    make(("0.0.0.0", port)).serve_forever()

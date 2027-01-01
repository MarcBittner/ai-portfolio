"""A standard-library server: the page, its few calls, and the Web API the agent talks to."""

import hashlib
import hmac
import json
import re
import secrets
import threading
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote, urlsplit

from . import agent, cost, data, decide, evaluate, fingerprint, webapi
from .client import Dataverse

STATIC = Path(__file__).resolve().parent / "static"
TYPES = {"html": "text/html", "js": "text/javascript", "css": "text/css", "txt": "text/plain"}
PREPARED = ("Q41", "Q43", "Q53", "Q49", "Q36", "Q37", "Q10", "Q47")
MAX_BODY = 2000
MAX_SESSIONS = 300


class Session:
    def __init__(self, app):
        self.sid = secrets.token_hex(12)
        self.records = webapi.Records()
        self.cards, self.latest = {}, None
        self.lock = threading.Lock()  # one press at a time; the records have their own lock
        self.tokens = {p: app.token(self.sid, p) for p in data.load("world")["people"]}


class Route(NamedTuple):
    method: str
    pattern: str
    handler: str
    public: bool


def _routes():
    base = re.escape(webapi.BASE)
    account = base + "/accounts\\(([0-9a-f-]{36})\\)"
    public = [
        ("GET", "/", "page"),
        ("GET", "/static/(app\\.js|style\\.css|adaptivecards\\.min\\.js|adaptivecards\\.LICENSE\\.txt)", "static"),
        ("GET", "/health", "health"),
        ("GET", "/api/options", "options"),
        ("POST", "/api/ask", "ask"),
        ("POST", "/api/decide", "decide"),
        ("POST", "/api/meanwhile", "meanwhile"),
        ("POST", "/api/reset", "reset"),
        ("GET", "/connector\\.json", "connector"),
        ("GET", "/evaluation\\.csv", "evaluation"),
    ]
    closed = [("GET", base + "/accounts", "accounts"), ("GET", account, "account"), ("PATCH", account, "patch"),
              ("GET", base + "/incidents", "incidents")]
    return [Route(*r, True) for r in public] + [Route(*r, False) for r in closed]


class App:
    def __init__(self):
        self.routes = _routes()
        self.secret = secrets.token_bytes(32)
        self.sessions = OrderedDict()
        self.lock = threading.Lock()
        self.port = None

    def token(self, sid, person):
        sign = hmac.new(self.secret, f"{sid}.{person}".encode(), hashlib.sha256).hexdigest()
        return f"{sid}.{person}.{sign}"

    def new_session(self):
        session = Session(self)
        with self.lock:
            self.sessions[session.sid] = session
            while len(self.sessions) > MAX_SESSIONS:
                self.sessions.popitem(last=False)
        return session

    def session(self, sid):
        with self.lock:
            if sid in self.sessions:
                self.sessions.move_to_end(sid)
            return self.sessions.get(sid)

    def drop(self, session):
        with self.lock:
            self.sessions.pop(session.sid, None)

    def client(self, session, person, acting_for=None):
        return Dataverse(self.port, session.tokens[person], acting_for)

    def principal(self, headers):
        """(session, identities) for a Web API call, or a 401/403."""
        token = headers.get("Authorization", "").removeprefix("Bearer ")
        parts = token.split(".")
        if len(parts) != 3 or not hmac.compare_digest(token.encode(), self.token(parts[0], parts[1]).encode()):
            raise webapi.Problem(401, "0x80072560", "A valid token is required.")
        session = self.session(parts[0])
        if not session:
            raise webapi.Problem(401, "0x80072560", "This token has expired.")
        person, acting_for = parts[1], headers.get("CallerObjectId")
        if not acting_for:
            return session, [person]
        people = data.load("world")["people"]
        other = next((p for p in people if data.object_id(p) == acting_for), None)
        if not person.startswith("svc_") or not other:
            raise webapi.denied("act for another user")
        return session, [person, other]

    def options(self):
        world = data.load("world")
        rows = {r["id"]: r for r in data.load("testset")}
        requests = []
        for key in PREPARED:
            person = world["people"][rows[key]["person"]]
            requests.append({"id": key, "text": rows[key]["text"], "name": person["name"], "job": person["job"],
                             "team": world["units"][person["unit"]]["name"],
                             "channel": "a phone app without sign-in" if rows[key]["channel"] == "mobile" else "Teams",
                             "connected": person["connected"]})
        return {"requests": requests}

    def ask(self, session, body):
        row = next((r for r in data.load("testset") if r["id"] == body.get("request")), None)
        mode = body.get("connection")
        if not row or mode not in agent.CONNECTIONS:
            return 422, {"message": "Choose one of the prepared requests and one of the three sign-ins."}
        with session.lock:
            while len(session.cards) > 20:
                session.cards.pop(next(iter(session.cards)))
            session.latest = None  # every earlier card is now an older card
            answer = agent.converse(self, session, row, mode, row["person"], row["channel"])
        result = evaluate.run(self, mode)
        answer["test"] = {runner: result[runner] for runner in ("builder", "people")}
        answer["cost"] = cost.estimate(result["usage"])
        answer["live"] = fingerprint.line(fingerprint.environment(mode),
                                          fingerprint.environment(mode, data.load("live")))
        return 200, answer


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    timeout = 20

    def log_message(self, *args):
        pass

    def send(self, status, body=b"", kind="application/json", extra=()):
        if not isinstance(body, bytes):
            body = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(status)
        if status != 204:
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.close_connection:
            self.send_header("Connection", "close")  # the client opens a new one instead of failing
        for name, value in extra:
            self.send_header(name, value)
        self.end_headers()
        if status != 204 and self.command != "HEAD":
            self.wfile.write(body)

    def body(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            size = -1
        if not 0 <= size <= MAX_BODY:
            self.close_connection = True
            raise webapi.Problem(413, "too_large", "The request is too large.")
        raw = self.rfile.read(size)
        try:
            return json.loads(raw) if raw else {}
        except ValueError:
            raise webapi.Problem(422, "not_json", "The body is not JSON.") from None

    def handle_one(self):
        app = self.server.app
        url = urlsplit(self.path)
        path = unquote(url.path)
        for route in app.routes:
            found = re.fullmatch(route.pattern, path)
            if found and route.method == self.command:
                break
        else:
            self.close_connection = True
            return self.send(404, {"message": "Not found."})
        try:
            if not route.public:
                return self.web_api(app, route, found, url.query)
            return self.page_call(app, route, found)
        except webapi.Problem as problem:
            self.close_connection = True
            return self.send(problem.status, problem.body)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = handle_one

    def web_api(self, app, route, found, query):
        session, who = app.principal(self.headers)  # closed unless the token says who is asking
        records = session.records
        if route.handler == "accounts":
            return self.send(200, webapi.list_accounts(records, who, query))
        if route.handler == "account":
            return self.send(200, webapi.get_account(records, who, found.group(1), query))
        if route.handler == "incidents":
            return self.send(200, webapi.list_incidents(records, who, query))
        webapi.patch_account(records, who, found.group(1), self.body(), self.headers.get("If-Match"))
        return self.send(204)

    def page_call(self, app, route, found):
        name = route.handler
        if name == "page":
            return self.send(200, (STATIC / "index.html").read_bytes(), "text/html")
        if name == "static":
            file = found.group(1)
            return self.send(200, (STATIC / file).read_bytes(), TYPES[file.rsplit(".", 1)[1]])
        if name == "health":
            return self.send(200, {"status": "ok"})
        if name == "options":
            return self.send(200, app.options())
        if name == "connector":
            return self.send(200, (data.DIR / "connector.json").read_bytes(),
                             extra=[("Content-Disposition", 'attachment; filename="connector.json"')])
        if name == "evaluation":
            return self.send(200, evaluate.as_csv(), "text/csv",
                             [("Content-Disposition", 'attachment; filename="evaluation.csv"')])
        body = self.body()
        if not isinstance(body, dict) or not all(isinstance(v, str) for v in body.values()):
            return self.send(422, {"message": "Expected a JSON object of texts."})
        cookie = re.search(r"\bsid=([0-9a-f]{24})\b", self.headers.get("Cookie", ""))
        session = app.session(cookie.group(1)) if cookie else None
        extra = []
        if not session or name == "reset":
            if session:
                app.drop(session)
            session = app.new_session()
            extra = [("Set-Cookie", f"sid={session.sid}; Path=/; HttpOnly; SameSite=Lax")]
        if name == "reset":
            return self.send(200, {"message": "The sample data is back."}, extra=extra)
        if name == "ask":
            status, result = app.ask(session, body)
        else:
            with session.lock:
                status, result = getattr(decide, name)(app, session, body)
        return self.send(status, result, extra=extra)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64  # the test run opens many loopback connections at once


def make_server(host, port):
    httpd = Server((host, port), Handler)
    httpd.app = App()
    httpd.app.port = httpd.server_address[1]
    return httpd

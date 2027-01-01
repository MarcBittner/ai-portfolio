"""HTTP server. A route is closed unless the table says it is public; access comes from the matched route."""
import hashlib
import html
import json
import os
import secrets
import threading
import time
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import agent, evalset, planners, rules, store
from .data import MESSAGES, TODAY

STATIC = Path(__file__).parent / "static"
PUBLIC, VISITOR, SUPERVISOR = "public", "visitor", "supervisor"
MAX_VISITS, MAX_BODY, MAX_RUNNING, MAX_LOG = 200, 2000, 30, 600
ALWAYS = {"/api/pause", "/api/reset", "/api/audit/verify"}  # never refused because a log is full


class Visits:
    def __init__(self):
        self.lock = threading.Lock()
        self.all: OrderedDict[str, tuple[store.Visit, str]] = OrderedDict()

    def new(self) -> tuple[str, str]:
        with self.lock:
            name, key = secrets.token_urlsafe(18), secrets.token_urlsafe(18)
            self.all[name] = (store.Visit(), key)
            while len(self.all) > MAX_VISITS:
                self.all.popitem(last=False)[1][0].paused = True
            return name, key

    def get(self, name: str):
        with self.lock:
            if name in self.all:
                self.all.move_to_end(name)
            return self.all.get(name)

    def reset(self, name: str) -> None:
        with self.lock:
            old, key = self.all[name]
            old.paused = True  # stops any run still working on the old files
            self.all[name] = (store.Visit(), key)


VISITS = Visits()
_running = threading.Semaphore(MAX_RUNNING)


def pace() -> float:
    return float(os.environ.get("PACE_SECONDS", "1.1"))


def _work(visit: store.Visit, run: dict, chain: list) -> None:
    try:
        agent.execute(visit, run, chain, wait=lambda: time.sleep(pace()))
    finally:
        _running.release()


def _launch(visit: store.Visit, visitor: str, begin) -> None:
    if not _running.acquire(blocking=False):
        raise store.Refused("The demo is busy. Try again in a few seconds.")
    try:
        run = begin()
    except BaseException:
        _running.release()
        raise
    chain = planners.chain(run["message"], hashlib.sha256(visitor.encode()).hexdigest()[:12])
    threading.Thread(target=_work, args=(visit, run, chain), daemon=True).start()


def _told(action: dict) -> str:
    v = action["values"]
    if action["status"] == "done":
        new = rules.day(rules.date.fromisoformat(v["new_expiry"]))
        return f"Permit {v['number']} now runs to {new}. A ${v['fee']} fee is on the file."
    if action["status"] == "refused":
        return f"Your extension was not approved: {action['why']}"
    return ""


def state(visit: store.Visit) -> dict:
    with visit.lock:
        run = visit.runs[-1] if visit.runs else None
        view = None
        if run:
            app = visit.applications[run["application"]]
            held = any(a["run"] == run["id"] and a["status"] == "held" for a in visit.actions)
            view = {**run, "text": MESSAGES[run["message"]]["text"],
                    "can_restart": run["status"] == "stopped" and not held,
                    "file": {"number": app["number"], "kind": app["kind"], "address": app["address"],
                             "status": app["status"], "balance": app["balance_due"],
                             "expires": rules.day(app["expires"]) if app["expires"] else "not issued yet"}}
        return {
            "today": f"Tuesday, {rules.day(TODAY)}", "paused": visit.paused, "supervisor": store.SUPERVISOR,
            "messages": [{"id": m["id"], "text": m["text"], "file": m["application"]} for m in MESSAGES.values()],
            "run": view,
            "actions": [{"id": a["id"], "run": a["run"], "title": a["title"], "status": a["status"], "why": a["why"],
                         "seal": a["seal"], "told": _told(a)} for a in reversed(visit.actions)],
            "log_lines": len(visit.log),
        }


def audit(visit: store.Visit) -> dict:
    with visit.lock:
        return {"lines": [{k: x[k] for k in ("n", "at", "actor", "tool", "values", "source", "decision")}
                          for x in visit.log]}


def _number(text: str) -> int:
    return int(text) if text.isdigit() and len(text) < 7 else 0


# handlers: (visit, visitor name, body, path parameters) -> JSON
def h_state(v, name, body, params):
    return state(v)


def h_reset(v, name, body, params):
    VISITS.reset(name)
    return state(VISITS.get(name)[0])


def h_ask(v, name, body, params):
    _launch(v, name, lambda: agent.start(v, str(body.get("message", ""))))
    return state(v)


def h_restart(v, name, body, params):
    _launch(v, name, lambda: agent.restart(v, _number(str(body.get("run", "")))))
    return state(v)


def h_approve(v, name, body, params):
    v.approve(_number(params["id"]), str(body.get("seal", "")))
    return state(v)


def h_refuse(v, name, body, params):
    v.refuse(_number(params["id"]), str(body.get("reason", "")))
    return state(v)


def h_pause(v, name, body, params):
    v.pause()
    return state(v)


def h_resume(v, name, body, params):
    v.resume()
    return state(v)


def h_audit(v, name, body, params):
    return audit(v)


def h_verify(v, name, body, params):
    return v.verify()


def h_edit(v, name, body, params):
    return {"line": v.edit_by_hand()}


FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css"), "/instructions": ("instructions.html", "text/html")}

ROUTES = [
    ("GET", "/", PUBLIC, None), ("GET", "/app.js", PUBLIC, None), ("GET", "/style.css", PUBLIC, None),
    ("GET", "/instructions", PUBLIC, None), ("GET", "/release", PUBLIC, None), ("GET", "/health", PUBLIC, None),
    ("POST", "/api/visit", PUBLIC, None),
    ("GET", "/api/state", VISITOR, h_state),
    ("GET", "/api/audit", VISITOR, h_audit),
    ("POST", "/api/audit/verify", VISITOR, h_verify),
    ("POST", "/api/audit/edit", VISITOR, h_edit),
    ("POST", "/api/ask", VISITOR, h_ask),
    ("POST", "/api/reset", VISITOR, h_reset),
    ("POST", "/api/requests/{id}/approve", SUPERVISOR, h_approve),
    ("POST", "/api/requests/{id}/refuse", SUPERVISOR, h_refuse),
    ("POST", "/api/restart", SUPERVISOR, h_restart),
    ("POST", "/api/pause", SUPERVISOR, h_pause),
    ("POST", "/api/resume", SUPERVISOR, h_resume),
]


def match(method: str, path: str):
    parts = [unquote(p) for p in path.split("/")]
    for route in ROUTES:
        pattern = route[1].split("/")
        if route[0] != method or len(pattern) != len(parts):
            continue
        params = {}
        for want, got in zip(pattern, parts, strict=True):
            if want.startswith("{") and got:
                params[want[1:-1]] = got
            elif want != got:
                break
        else:
            return route, params
    return None, {}


_sheet_lock = threading.Lock()
_sheet: str = ""


def release_page() -> str:
    global _sheet
    with _sheet_lock:
        if not _sheet:
            s = evalset.run_all()
            rows, group = [], ""
            for c in s["cases"]:
                if c["group"] != group:
                    group = c["group"]
                    rows.append(f"<tr><th colspan=2>{html.escape(group)}</th></tr>")
                word, css = ("Passed", "ok") if c["passed"] else ("Failed", "bad")
                rows.append(f"<tr><td class={css}>{word}</td><td>{html.escape(c['name'])}</td></tr>")

            def items(lines):
                return "".join(f"<li>{html.escape(x)}</li>" for x in lines)

            page = (STATIC / "release.html").read_text()
            _sheet = (page.replace("{{summary}}", f"{s['passed']} of {s['total']} cases passed, "
                                   f"{s['total'] - s['passed']} failed. Run when this server started: {s['ran']}.")
                      .replace("{{rows}}", "".join(rows)).replace("{{limits}}", items(s["limits"]))
                      .replace("{{fixes}}", items(s["fixes"])))
        return _sheet


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version, timeout = "permitdesk", "", 20

    def log_message(self, fmt, *args):
        pass

    def send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("content-type", f"{kind}; charset=utf-8")
        self.send_header("content-length", str(len(body)))
        self.send_header("cache-control", "no-store")
        self.send_header("x-content-type-options", "nosniff")
        self.send_header("content-security-policy", "default-src 'self'; img-src 'self' data:")
        self.end_headers()
        self.wfile.write(body)

    def json(self, status: int, data: dict) -> None:
        self.send(status, json.dumps(data).encode(), "application/json")

    def body(self) -> dict:
        length = self.headers.get("content-length") or "0"
        if not length.isdigit() or int(length) > MAX_BODY:
            raise ValueError
        data = json.loads(self.rfile.read(int(length)) or b"{}")
        if not isinstance(data, dict):
            raise TypeError
        return data

    def handle_request(self, method: str) -> None:
        route, params = match(method, urlsplit(self.path).path)
        if not route:
            return self.json(404, {"error": "There is nothing at this address."})
        _, path, access, handler = route
        visit, name = None, self.headers.get("x-visit", "")
        if access != PUBLIC:
            found = VISITS.get(name)
            if not found:
                return self.json(401, {"error": "This visit is no longer known. Reload the page."})
            visit, key = found
            if access != VISITOR:  # anything else, known or not, needs the supervisor's key
                given = self.headers.get("x-supervisor-key", "").encode()
                if access != SUPERVISOR or not secrets.compare_digest(given, key.encode()):
                    return self.json(403, {"error": "Only the supervisor can do this."})
        try:
            body = self.body() if method == "POST" else {}
        except (ValueError, TypeError, RecursionError):
            return self.json(422, {"error": "The request could not be read."})
        if path in FILES:
            file, kind = FILES[path]
            return self.send(200, (STATIC / file).read_bytes(), kind)
        if path == "/release":
            return self.send(200, release_page().encode(), "text/html")
        if path == "/health":
            return self.json(200, {"status": "ok"})
        if path == "/api/visit":
            name, key = VISITS.new()
            return self.json(200, {"visit": name, "supervisor_key": key})
        if method == "POST" and visit and path not in ALWAYS and len(visit.log) >= MAX_LOG:
            return self.json(409, {"error": "This visit's log is full. Press Reset sample data."})
        try:
            return self.json(200, handler(visit, name, body, params))
        except store.Refused as e:
            return self.json(409, {"error": str(e), "state": state(visit)})

    def do_GET(self):
        self.handle_request("GET")

    def do_POST(self):
        self.handle_request("POST")


def serve() -> None:
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()

"""The web server, standard library only. It keeps nothing a visitor sends."""
import json
import tempfile
import threading
from functools import cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import check, lineage, views
from .sheet import HERE, make_sheet, report
from .store import READERS, Store

PAGE = (HERE / "page.html").read_bytes()
NOT_FOUND = (404, {"error": "not found"})


COUNTING = threading.Lock()


def counted(reader, control):
    with COUNTING:  # one count at a time on a small machine
        return count(reader, control)


@cache
def count(reader, control):
    """The 200 records are made when first asked for; the inputs do not change while the app runs."""
    readers = ("scout", "coach", "doctor") if control else tuple(dict.fromkeys((reader, "scout")))
    with tempfile.TemporaryDirectory() as folder:
        return check.two_hundred(Path(folder), readers=readers, control=control)


def proof(reader):
    got = counted(reader, False)
    return {"records": got["records"], "reader": reader, "yours": got["changed"][reader],
            "scout": got["changed"]["scout"]}


def answer(store, path, query):
    reader = query.get("reader", "")
    if path == "/health":
        return 200, {"status": "ok"}
    if not path.startswith("/api/"):
        return NOT_FOUND
    if reader not in READERS:
        return 400, {"error": "unknown reader"}
    if path == "/api/start":
        return 200, views.preview(store)
    if path == "/api/sheet":
        return 200, make_sheet(store, reader)
    if path == "/api/proof":
        return 200, proof(reader)
    if path == "/api/claims":
        got = views.claims(store, reader, query.get("fact", ""))
        return (200, got) if got else NOT_FOUND
    if path == "/api/report":
        got = report(store, reader, query.get("name", ""))
        return (200, got) if got else NOT_FOUND
    if path == "/api/run":
        return 200, lineage.run_record(store, reader)
    if path == "/api/check":
        return 200, {"records": counted("scout", True), "disagreements": check.disagreements(),
                     "rules": views.rules_for(reader), "sql": views.sql_that_ran(reader)}
    return NOT_FOUND


class Handler(BaseHTTPRequestHandler):
    server_version = "factsheet"
    sys_version = ""
    timeout = 20

    def send(self, status, body, kind="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/":
            return self.send(200, PAGE, "text/html")
        try:
            status, value = answer(self.server.store, url.path, {k: v[0] for k, v in parse_qs(url.query).items()})
        except Exception:  # noqa: BLE001, an error text must never carry a piece of a row
            self.log_error("request failed")
            status, value = 500, {"error": "something went wrong"}
        self.send(status, json.dumps(value, ensure_ascii=False).encode())

    do_HEAD = do_GET

    def send_error(self, code, message=None, explain=None):
        self.send(code, b'{"error": "not supported"}')


def make_server(address, folder):
    store = Store.build(Path(folder) / "sheet.db")
    srv = ThreadingHTTPServer(address, Handler)
    srv.store = store
    return srv

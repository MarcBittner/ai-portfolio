"""A small read-only web server. It keeps no state, so two visitors never see each other's taps."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from splitpicker import answer, proposal

HERE = Path(__file__).parent
PAGE = (HERE / "page.html").read_bytes()
FLEET = json.loads((HERE / "data" / "fleet_count.json").read_text())
LONGEST_QUERY = 300


class Refused(ValueError):
    pass


def respond(answers, path, query):
    """(status, content type, body, extra headers) for a GET."""
    if path == "/health":
        return 200, "application/json", b'{"status":"ok"}', {}
    if path == "/":
        return 200, "text/html; charset=utf-8", PAGE, {}
    if path not in ("/api/view", "/api/answer", "/api/split", "/api/proposal.html"):
        return _json(404, {"error": "Nothing here."})
    if len(query) > LONGEST_QUERY:
        return _json(422, {"error": "That request is too long."})
    values = {k: v[-1] for k, v in parse_qs(query).items()}
    chosen = answers.get(values.get("set", "main"))
    if chosen is None:
        return _json(422, {"error": "There is no such set of clients."})
    if path == "/api/view":
        return _json(200, chosen.view() | {"fleet": FLEET})
    if path == "/api/answer":
        return _json(200, chosen.answer())
    if path == "/api/proposal.html":
        return (200, "text/html; charset=utf-8", proposal.html(chosen).encode(),
                {"Content-Disposition": 'attachment; filename="database-split-proposal.html"'})
    try:
        moved, tapped = _clients(chosen, values)
    except Refused as error:
        return _json(422, {"error": str(error)})
    return _json(200, chosen.split(moved, tapped))


def _clients(chosen, values):
    moved = {s for s in values.get("moved", "").split(",") if s}
    tapped = values.get("tap") or None
    if not (moved | ({tapped} if tapped else set())) <= set(chosen.planner.slugs):
        raise Refused("There is no such client.")
    return moved, tapped


def _json(status, body):
    return status, "application/json", json.dumps(body).encode(), {}


def handler(answers):
    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def _send(self, with_body):
            url = urlsplit(self.path)
            status, kind, body, extra = respond(answers, url.path, url.query)
            self.send_response(status)
            headers = {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store",
                       "X-Content-Type-Options": "nosniff", **extra}
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            if with_body:
                self.wfile.write(body)

        def do_GET(self):
            self._send(True)

        def do_HEAD(self):
            self._send(False)

        def log_message(self, *args):
            pass

    return Handler


def main():
    answers = answer.load_all()
    port = int(os.environ.get("PORT") or 8080)
    ThreadingHTTPServer(("0.0.0.0", port), handler(answers)).serve_forever()

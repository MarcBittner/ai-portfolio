"""A small read-only server. Nothing a visitor sends is kept."""

import json
import os
from datetime import timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np

from groupcheck.answer import FIRST_OPENING, day, four_lines
from groupcheck.build import data_dir
from groupcheck.check import LIMITS, check

PAGE = Path(__file__).parent / "static" / "index.html"
PERCENT = {str(round(limit * 100)): limit for limit in LIMITS}


class App:
    def __init__(self, directory):
        read = lambda name: json.loads((directory / name).read_text())
        test = read("test.json")
        self.counts = np.array(test["counts"])
        self.days = test["days"]
        self.sql = read("dbt.json")
        self.count = read("count.json")

    def start(self):
        total = check(self.counts, 0.10, self.days)["total"]
        last = FIRST_OPENING + timedelta(days=self.days - 1)
        return {"total": total, "days": self.days, "first": day(FIRST_OPENING), "last": day(last)}

    def check(self, limit):
        result = check(self.counts, limit, self.days)
        return {
            **result,
            "answer": four_lines(result),
            "count": self.count["limits"][f"{limit:.2f}"],
            "false_alarms": self.count["false_alarms"],
        }


def handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def send(self, status, body, kind="application/json"):
            if kind == "application/json":
                body = json.dumps(body, allow_nan=False).encode()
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
                self.send(HTTPStatus.OK, PAGE.read_bytes(), "text/html")
            elif url.path == "/health":
                self.send(HTTPStatus.OK, {"ok": True})
            elif url.path == "/api/start":
                self.send(HTTPStatus.OK, app.start())
            elif url.path == "/api/sql":
                self.send(HTTPStatus.OK, app.sql)
            elif url.path == "/api/check":
                limit = PERCENT.get(parse_qs(url.query).get("limit", ["10"])[0])
                if limit is None:
                    self.send(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": "The limit is 5, 10 or 15."})
                else:
                    self.send(HTTPStatus.OK, app.check(limit))
            else:
                self.send(HTTPStatus.NOT_FOUND, {"error": "There is no such page."})

        do_HEAD = do_GET

    return Handler


def make_server(port, directory=None):
    return ThreadingHTTPServer(("0.0.0.0", port), handler(App(directory or data_dir())))


def main():
    server = make_server(int(os.environ.get("PORT", "8080")))
    print(f"listening on port {server.server_address[1]}", flush=True)
    server.serve_forever()

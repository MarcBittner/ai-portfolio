"""The order system: a small HTTP service with its own token, and the client that asks it again."""

import json
import threading
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PATH = Path(__file__).parent / "data" / "orders.json"
TRIES = 4


class OrderSystemError(Exception):
    pass


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        server = self.server
        if not compare_digest(self.headers.get("Authorization", ""), f"Bearer {server.token}"):
            return self._send(401, {"error": "bad token"})
        caller = self.headers.get("X-Caller", "")
        with server.lock:
            if len(server.counts) > 2000:
                server.counts.clear()
            server.counts[caller] += 1
            count = server.counts[caller]
        # Call 2, 12, 22, ... of each caller fails: one in ten, and the first check already shows it.
        if count % 10 == 2:
            return self._send(503, {"error": "busy, ask again"})
        kind, _, number = self.path.strip("/").partition("/")
        record = server.records.get(number)
        if kind != "invoices" or record is None:
            return self._send(404, {"error": "not found"})
        return self._send(200, record)

    def _send(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def start_service(token, port=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    server.daemon_threads = True
    server.token = token
    server.records = json.loads(PATH.read_text())
    server.counts = Counter()
    server.lock = threading.Lock()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@dataclass(frozen=True)
class Call:
    path: str
    status: int


class Client:
    def __init__(self, url, token, caller):
        self.url, self.token, self.caller = url, token, caller
        self.calls = []

    def invoice(self, number):
        """The invoice with its order and payments, or None when the system has no such invoice."""
        path = f"/invoices/{number}"
        request = urllib.request.Request(
            self.url + path, headers={"Authorization": f"Bearer {self.token}", "X-Caller": self.caller})
        # Never through a proxy: the service is on this machine.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(TRIES):
            try:
                with opener.open(request, timeout=3) as response:
                    self.calls.append(Call(path, response.status))
                    return json.load(response)
            except urllib.error.HTTPError as error:
                self.calls.append(Call(path, error.code))
                if error.code == 404:
                    return None
                if error.code < 500:
                    raise OrderSystemError(f"refused with {error.code}") from error
            except OSError:
                self.calls.append(Call(path, 0))
        raise OrderSystemError("no answer")

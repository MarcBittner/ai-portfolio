"""The page's API, with the drill itself replaced: what a visitor may ask and what two visitors see."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from breakdrill import web


class FakeService:
    def __init__(self):
        self.lock, self.run_data, self.ready = threading.Lock(), None, True
        self.accepted, self.rebuilt, self.release = {"k": 1}, 0, threading.Event()

    def claim(self, kind, weakness=False, when=3):
        if kind not in ("primary", "table", "app", "cert") or when not in (3, 8, 15):
            raise ValueError("unknown choice")
        if not self.lock.acquire(blocking=False):
            return None
        self.run_data = {"id": "run-" + kind, "done": False, "phase": "Broken", "steps": [], "kind": kind}
        return self.run_data

    def execute(self, run):
        self.release.wait(5)
        run["done"] = True
        self.lock.release()

    def watch(self):
        pass

    def parts(self):
        return {"db-a": "up"}

    def rebuild(self):
        self.rebuilt += 1


@pytest.fixture
def server():
    service = FakeService()
    httpd = web.make_server(service, 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def call(path, body=None):
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
        request = urllib.request.Request(base + path, data, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, reply.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    yield service, call
    service.release.set()
    httpd.shutdown()


def test_health_page_and_unknown_paths(server):
    _, call = server
    assert call("/health")[0] == 200
    assert b"<h1" in call("/")[1]
    assert call("/app.js")[0] == 200
    assert call("/../web.py")[0] == 404
    assert call("/%2e%2e/web.py")[0] == 404


def test_only_listed_choices_are_accepted(server):
    _, call = server
    assert call("/api/run", {"kind": "rm -rf"})[0] == 422
    assert call("/api/run", {"kind": "table", "when": 99})[0] == 422
    assert call("/api/run", b"not json")[0] == 422
    assert call("/api/run", b"x" * 5000)[0] == 422


def test_one_drill_at_a_time_and_nobody_sees_another_visitors_result(server):
    service, call = server
    status, body = call("/api/run", {"kind": "primary"})
    assert status == 202 and json.loads(body)["run"] == "run-primary"
    assert call("/api/run", {"kind": "app"})[0] == 409
    assert call("/api/reset", {"run": ""})[0] == 409
    mine = json.loads(call("/api/state?run=run-primary")[1])
    theirs = json.loads(call("/api/state?run=other")[1])
    assert mine["run"]["kind"] == "primary" and not mine["busy_other"]
    assert theirs["run"] is None and theirs["busy_other"] and theirs["parts"] is None
    service.release.set()


def test_reset_puts_the_service_back(server):
    service, call = server
    assert call("/api/reset", {"run": ""})[0] == 200
    assert service.rebuilt == 1

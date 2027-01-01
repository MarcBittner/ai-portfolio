import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest

from permitdesk import planners, web

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
import route_check


def serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


@pytest.fixture(scope="module")
def base():
    server, url = serve(web.Handler)
    yield url
    server.shutdown()


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setenv("PACE_SECONDS", "0")


class Desk:
    def __init__(self, base):
        self.base = base
        _, me = route_check.send(base, "POST", "/api/visit", {})
        self.headers = {"x-visit": me["visit"], "x-supervisor-key": me["supervisor_key"]}

    def send(self, path, body=None, method="POST"):
        import urllib.error
        import urllib.request
        req = urllib.request.Request(self.base + path, method=method, headers=self.headers,
                                     data=json.dumps(body or {}).encode() if method == "POST" else None)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def state(self):
        return self.send("/api/state", method="GET")[1]

    def ask(self, message):
        assert self.send("/api/ask", {"message": message})[0] == 200
        for _ in range(200):
            s = self.state()
            if s["run"]["status"] != "running":
                return s
            time.sleep(0.02)
        raise AssertionError("the run did not finish")


def test_every_route_is_listed():
    assert {(m, p): a for m, p, a, _ in web.ROUTES} == route_check.EXPECTED


def test_protected_routes_stay_closed_however_they_are_spelled(base):
    assert route_check.check(base) == []


def test_a_route_added_without_access_stays_closed(base, monkeypatch):
    monkeypatch.setattr(web, "ROUTES", [*web.ROUTES, ("POST", "/api/new", "unheard-of", web.h_pause)])
    assert Desk(base).send("/api/new")[0] == 403


def test_the_whole_path_ask_sign_verify_reset(base):
    d = Desk(base)
    s = d.ask("extend")
    assert s["run"]["source"] == "recorded"
    [a] = s["actions"]
    status, s = d.send(f"/api/requests/{a['id']}/approve", {"seal": a["seal"]})
    assert status == 200 and s["run"]["file"]["expires"] == "March 31, 2027" and s["run"]["file"]["balance"] == 45
    status, again = d.send(f"/api/requests/{a['id']}/approve", {"seal": a["seal"]})
    assert status == 409 and "already signed" in again["error"]
    assert d.send("/api/audit/verify")[1]["ok"]
    d.send("/api/audit/edit")
    assert not d.send("/api/audit/verify")[1]["ok"]
    assert d.send("/api/reset")[1]["run"] is None


def test_two_visitors_do_not_see_each_other(base):
    a, b = Desk(base), Desk(base)
    a.send("/api/pause")
    assert a.state()["paused"] and not b.state()["paused"]
    assert b.ask("height")["run"]["status"] == "done" and a.state()["run"] is None


def test_bad_input_is_422_or_409_never_a_crash(base):
    d = Desk(base)
    assert d.send("/api/ask", {"message": "x" * 5000})[0] == 422
    assert d.send("/api/ask", {"message": "nothing"})[0] == 409
    assert d.send("/api/requests/abc/approve", {"seal": 1})[0] == 409
    assert d.send("/api/restart", {"run": []})[0] == 409


class FakeGateway(BaseHTTPRequestHandler):
    reply: ClassVar[dict] = {}
    status = 200

    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"]))
        body = json.dumps(self.reply).encode()
        self.send_response(self.status)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def test_a_live_model_is_named_and_checked(base, monkeypatch):
    call = {"function": {"name": "draft_reply", "arguments": json.dumps(
        {"body": "Your fee is $1.", "cites": [], "to_person": True})}}
    FakeGateway.reply, FakeGateway.status = {"model": "test-model", "choices": [{"message": {"tool_calls": [call]}}]}, 200
    server, url = serve(FakeGateway)
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    monkeypatch.setenv("PERMIT_LIVE_MODEL", "1")
    s = Desk(base).ask("height")
    assert s["run"]["source"] == "live" and s["run"]["model"] == "test-model" and s["run"]["status"] == "blocked"
    server.shutdown()


@pytest.mark.parametrize("reply,status", [({}, 500), ({"choices": [{"message": {"content": "hi"}}]}, 200),
                                          ({"x_tier": "offline", "choices": []}, 200)])
def test_when_the_live_model_gives_nothing_usable_the_recording_answers(base, monkeypatch, reply, status):
    FakeGateway.reply, FakeGateway.status = reply, status
    server, url = serve(FakeGateway)
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    monkeypatch.setenv("PERMIT_LIVE_MODEL", "1")
    s = Desk(base).ask("height")
    assert s["run"]["source"] == "recorded" and s["run"]["status"] == "done"
    server.shutdown()


def test_a_held_request_from_an_earlier_message_can_still_be_restarted(base):
    d = Desk(base)
    first = d.ask("extend")["run"]["id"]
    d.ask("height")
    s = d.send("/api/pause")[1]
    assert s["actions"][0]["status"] == "held" and s["actions"][0]["run"] == first
    d.send("/api/resume")
    assert d.send("/api/restart", {"run": first})[0] == 200


def test_a_full_log_stops_new_work_but_never_the_pause(base, monkeypatch):
    monkeypatch.setattr(web, "MAX_LOG", 1)
    d = Desk(base)
    d.ask("height")
    assert d.send("/api/ask", {"message": "height"})[0] == 409
    assert d.send("/api/pause")[0] == 200 and d.send("/api/resume")[0] == 409
    assert d.send("/api/reset")[0] == 200


def test_a_gateway_address_alone_does_not_switch_the_live_model_on(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    assert [p.source for p in planners.chain("extend")] == ["recorded", "rules"]

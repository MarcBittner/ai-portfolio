"""The running app, asked directly: the page is not needed to get a refusal."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from hotjoint import server


@pytest.fixture(scope="module")
def base():
    httpd = server.make_server(0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


class Visitor:
    def __init__(self, base):
        self.base, self.cookie = base, ""

    def call(self, path, body=None, raw=None):
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        headers = {"Cookie": self.cookie, "Content-Type": "application/json"}
        req = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            res = urllib.request.urlopen(req, timeout=30)
        except urllib.error.HTTPError as err:
            res = err
        if res.headers.get("Set-Cookie"):
            self.cookie = res.headers["Set-Cookie"].split(";")[0]
        text = res.read().decode()
        kind = res.headers.get("Content-Type", "")
        return res.status, json.loads(text) if "json" in kind else text


def approval(state, **change):
    d = state["orders"][state["repair"]]
    return {"repair": state["repair"], "name": "A. Reader", "role": state["approvers"][0],
            "part": d["new_part"], "tightening": d["tightening"]} | change


def test_health(base):
    assert Visitor(base).call("/health")[0] == 200


def test_walk_approve_download_and_new_draft(base):
    v = Visitor(base)
    assert v.call("/api/state")[1]["result"] is None
    state = v.call("/api/follow", {"report": "main"})[1]
    assert state["result"]["sentence"].startswith("Same spring washer in ")
    serial = state["result"]["cabinets"][0]["serial"]
    assert len(v.call(f"/api/cabinet?serial={serial}")[1]["steps"]) >= 4
    code, state = v.call("/api/approve", approval(state))
    assert code == 200 and state["approved"][0]["number"] == "CO-001"
    assert len(state["approved"][0]["fingerprint"]) == 64
    assert v.call("/api/approve", approval(state))[0] == 409
    state = v.call("/api/repair", {"repair": "tighten"})[1]
    assert state["approved"][0]["repair"] == "first"
    code, csv = v.call("/order/CO-001.csv")
    assert code == 200 and csv.splitlines()[0] == "Old line,New line,Quantity,Effective serial number"
    page = v.call("/order/CO-001/print")[1]
    assert "CO-001" in page and "safety lab is asked before the first visit" in page


def test_direct_approval_requests_are_refused(base):
    v = Visitor(base)
    assert v.call("/api/approve", {"repair": "first"})[0] == 409
    state = v.call("/api/follow", {"report": "main"})[1]
    for repair, part, value in (("tighten", None, 70), ("third", None, 55), ("first", None, 70),
                                ("first", "W-9999", 55)):
        d = state["orders"][repair]
        body = approval(state, repair=repair, part=part or d["new_part"], tightening=value)
        code, answer = v.call("/api/approve", body)
        assert code == 409 and answer["error"]
    assert v.call("/api/state")[1]["approved"] == []


def test_second_report_says_not_yet(base):
    state = Visitor(base).call("/api/follow", {"report": "second"})[1]
    assert "no checked cabinet with the second washer" in state["result"]["ruling"]
    assert state["orders"]["first"] is None and len(state["result"]["next_checks"]) == 5


def test_two_visitors_do_not_see_each_other(base):
    a, b = Visitor(base), Visitor(base)
    state = a.call("/api/follow", {"report": "main"})[1]
    a.call("/api/approve", approval(state))
    assert b.call("/api/state")[1]["approved"] == []
    assert b.call("/order/CO-001.csv")[0] == 404
    assert a.call("/api/reset", {})[1]["result"] is None


@pytest.mark.parametrize("path,body,raw,want", [
    ("/api/follow", {"report": "x"}, None, 422), ("/api/repair", {"repair": ["a"]}, None, 422),
    ("/api/follow", None, b"[1]", 422), ("/api/follow", None, b"{", 422),
    ("/api/follow", None, b"x" * 5000, 413), ("/api/cabinet?serial=nope", None, None, 404),
    ("/nothing", None, None, 404), ("/../pyproject.toml", None, None, 404),
])
def test_bad_requests(base, path, body, raw, want):
    assert Visitor(base).call(path, body, raw)[0] == want

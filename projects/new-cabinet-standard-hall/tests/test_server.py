"""The running app, asked directly: the page is not needed to get a refusal."""

import csv
import io
import json
import threading
import urllib.error
import urllib.request

import pytest

from hallstd import server


@pytest.fixture(scope="module")
def base():
    httpd = server.make_server(0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


class Visitor:
    def __init__(self, base):
        self.base, self.cookie = base, ""

    def call(self, path, body=None, raw=None, kind="application/json"):
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        headers = {"Cookie": self.cookie, "Content-Type": kind}
        req = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            res = urllib.request.urlopen(req, timeout=30)
        except urllib.error.HTTPError as err:
            res = err
        if res.headers.get("Set-Cookie"):
            self.cookie = res.headers["Set-Cookie"].split(";")[0]
        text = res.read().decode()
        return res.status, json.loads(text) if "json" in res.headers.get("Content-Type", "") else text


def signed(request, **other):
    return {"number": request["number"], "fingerprint": request["fingerprint"],
            "figures": request["figures"], "signer": "head", "decision": "approve"} | other


def test_health_and_first_visit(base):
    visitor = Visitor(base)
    assert visitor.call("/health") == (200, {"ok": True})
    status, state = visitor.call("/api/state")
    assert status == 200 and state["choice"] == "B" and state["result"] is None
    assert visitor.call("/")[0] == 200


def test_check_approve_and_the_server_refuses_a_changed_figure(base):
    visitor = Visitor(base)
    state = visitor.call("/api/check", {"cabinet": "B"})[1]
    assert state["result"]["headline"] == "48 of these cabinets fit, if 8 of 9 equipment types change."
    request = state["result"]["request"]
    status, reply = visitor.call("/api/decide", signed(request, signer="author"))
    assert status == 409 and "cannot approve" in reply["error"]
    assert visitor.call("/api/decide", signed(request))[1]["approved"] == request["number"]
    changed = signed(request, figures=request["figures"] | {"kg": 1500})
    status, reply = visitor.call("/api/decide", changed)
    assert status == 409 and "new request" in reply["error"]


def test_print_page_and_equipment_list(base):
    visitor = Visitor(base)
    assert visitor.call("/request/CR-001")[0] == 404
    request = visitor.call("/api/check", {"cabinet": "C"})[1]["result"]["request"]
    status, page = visitor.call("/request/CR-001")
    assert status == 200 and request["fingerprint"] in page
    rows = list(csv.DictReader(io.StringIO(visitor.call("/request/CR-001.csv")[1])))
    assert len(rows) == 9
    air = next(r for r in rows if r["Equipment"] == "Air cooler")
    assert (air["Revision 7"], air["Revision 8"], air["West"]) == ("200", "400", "200")


def test_visitors_do_not_see_each_other_and_reset_returns_the_first_visit(base):
    one, two = Visitor(base), Visitor(base)
    one.call("/api/check", {"cabinet": "A"})
    assert two.call("/api/state")[1]["result"] is None
    state = one.call("/api/reset", {})[1]
    assert state["result"] is None and state["choice"] == "B"


@pytest.mark.parametrize("raw", [b"[]", b"{", b'{"cabinet": "D"}', b'{"cabinet": ["B"]}', b'{"cabinet": 1}'])
def test_bad_input_is_refused(base, raw):
    assert Visitor(base).call("/api/check", raw=raw)[0] == 422


def test_large_and_foreign_requests_are_refused(base):
    assert Visitor(base).call("/api/check", raw=b"x" * 5000)[0] == 413
    assert Visitor(base).call("/api/check", raw=b"{}", kind="text/plain")[0] == 415
    assert Visitor(base).call("/../hall.py")[0] == 404

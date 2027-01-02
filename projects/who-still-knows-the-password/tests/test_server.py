"""Real requests against the running server: private copies, refusals, and the page's figures."""
import json
import re
import threading
import urllib.error
import urllib.request

import pytest

from whoknows import count, server


@pytest.fixture(scope="module")
def base():
    httpd = server.make_server(0, "127.0.0.1")
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


class Visitor:
    def __init__(self, base):
        self.base, self.cookie = base, ""

    def call(self, path, body=None, kind="application/json"):
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
        req = urllib.request.Request(self.base + path, data, {"Cookie": self.cookie, "Content-Type": kind})
        try:
            r = urllib.request.urlopen(req, timeout=10)
        except urllib.error.HTTPError as e:
            r = e
        self.cookie = (r.headers.get("Set-Cookie") or self.cookie).split(";")[0]
        text = r.read().decode()
        return r.status, json.loads(text) if r.headers["Content-Type"] == "application/json" else text


def test_two_visitors_do_not_see_each_other_and_reset_brings_the_first_visit_back(base):
    one, two = Visitor(base), Visitor(base)
    first = one.call("/api/state")[1]
    two.call("/api/state")
    assert one.call("/api/offboard", {"who": "p01"})[1]["done"]
    assert not two.call("/api/state")[1]["done"]
    assert one.call("/api/reset", {"who": "p01"})[1] == first


def test_path_to_the_file(base):
    v = Visitor(base)
    assert v.call("/api/export.csv?who=p01")[0] == 409
    v.call("/api/offboard", {"who": "p01"})
    assert v.call("/api/export.csv?who=p01")[0] == 409
    state = v.call("/api/choose", {"who": "p01", "login": "L1", "choice": "evening"})[1]
    status, text = v.call("/api/export.csv?who=p01")
    assert status == 200 and state["review"]["head"] == text.splitlines()[:3]


def test_the_other_two_leavers(base):
    v = Visitor(base)
    marcus = v.call("/api/offboard", {"who": "p02"})[1]["rows"]
    assert [r["system"] for r in marcus if r["word"] == "STILL OPEN"] == ["Shared login: Lab results portal"]
    priya = v.call("/api/offboard", {"who": "p03"})[1]["rows"]
    assert [r["word"] for r in priya if "login" in r] == ["cannot tell"]
    for who, login in (("p02", "L3"), ("p03", "L5")):
        v.call("/api/choose", {"who": who, "login": login, "choice": "now"})
        assert v.call(f"/api/export.csv?who={who}")[0] == 200


def test_bad_requests_are_refused_without_a_server_error(base):
    v = Visitor(base)
    for status, answer in [
        (409, v.call("/api/offboard", {"who": "p04"})), (409, v.call("/api/state?who=nobody")),
        (400, v.call("/api/offboard", b"[1]")), (400, v.call("/api/offboard", b"{")),
        (413, v.call("/api/offboard", b"x" * 2000)), (415, v.call("/api/reset", b"{}", "text/plain")),
        (404, v.call("/nothing")),
    ]:
        assert answer[0] == status


def test_the_figures_on_the_page_are_the_run(base):
    state = Visitor(base).call("/api/state")[1]
    fresh = count.evaluate(count.make_world(count.SHOWN_SEED))
    assert state["count"]["line"] == fresh["line"]
    assert state["count"]["history"] == fresh["history"]
    page = Visitor(base).call("/")[1]
    assert not re.search(r"finds \d+ of \d+", page)  # no figure is typed into the page itself

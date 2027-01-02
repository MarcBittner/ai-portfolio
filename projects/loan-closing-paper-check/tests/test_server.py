import json
import threading
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

import pytest

from closingcheck import server


@pytest.fixture(scope="module")
def address():
    srv = server.make(("127.0.0.1", 0))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


class Visitor:
    def __init__(self, address):
        self.address = address
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def call(self, path, body=None, raw=None):
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        try:
            with self.opener.open(self.address + path, data=data, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")


def test_health_and_page(address):
    assert Visitor(address).call("/health")[0] == 200
    with urllib.request.urlopen(address + "/", timeout=20) as r:
        assert b"before this battery project gets its loan" in r.read()


def test_approval_belongs_to_exactly_this_text(address):
    v = Visitor(address)
    first = v.call("/api/check", {})[1]
    assert v.call("/api/approve", {"text_id": first["request"]["id"]})[0] == 200
    struck = v.call("/api/strike", {"key": "name:county-permit", "out": True})[1]
    assert struck["approval"] is None
    assert struck["request"]["id"] != first["request"]["id"]
    assert v.call("/api/approve", {"text_id": first["request"]["id"]})[0] == 409
    assert v.call("/api/approve", {"text_id": struck["request"]["id"]})[1]["approval"]


def test_changing_when_we_ask_asks_for_approval_again(address):
    v = Visitor(address)
    first = v.call("/api/check", {})[1]
    v.call("/api/approve", {"text_id": first["request"]["id"]})
    later = v.call("/api/choice", {"choice": "B"})[1]
    assert later["request"]["id"] != first["request"]["id"]
    assert later["approval"] is None


def test_two_visitors_do_not_see_each_other(address):
    one, two = Visitor(address), Visitor(address)
    one.call("/api/check", {})
    two.call("/api/check", {})
    one.call("/api/choice", {"choice": "C"})
    assert two.call("/api/state")[1]["choice"] == "A"
    assert one.call("/api/reset", {})[1]["checked"] is False


def test_bad_input_is_refused(address):
    v = Visitor(address)
    assert v.call("/api/approve", {"text_id": "x"})[0] == 409
    v.call("/api/check", {})
    assert v.call("/api/choice", {"choice": "Z"})[0] == 422
    assert v.call("/api/strike", {"key": "nothing", "out": True})[0] == 422
    assert v.call("/api/check", raw=b"{" * 5000)[0] == 413
    assert v.call("/api/check", raw=b"[1]")[0] == 422
    assert v.call("/nowhere")[0] == 404


def test_at_most_200_visitors_are_kept():
    store = server.Store()
    for n in range(250):
        store.get(f"v{n}")
    assert len(store.visitors) == 200

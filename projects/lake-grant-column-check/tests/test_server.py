import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from lakecheck.server import Handler


@pytest.fixture(scope="module")
def base():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def get(base, path):
    with urlopen(base + path, timeout=10) as response:
        body = response.read()
        return json.loads(body) if response.headers["Content-Type"].startswith("application/json") else body


def test_health_page_and_request(base):
    assert get(base, "/health") == {"status": "ok"}
    assert b"Show what the platform could read" in get(base, "/")
    start = get(base, "/api/start")
    assert (start["needed"], len(start["forbidden"]), len(start["choices"]), start["default"]) == (11, 3, 4, "b-tag")


def test_preview_rows_follow_the_choice(base):
    name = get(base, "/api/review?choice=a-name")["preview"]
    assert len(name["rows"]) == 3 and [c["name"] for c in name["columns"] if c["personal"]] == [
        "technician_name", "technician_phone", "site_contact"]
    assert get(base, "/api/review?choice=c-tag-internal")["preview"]["rows"] == []
    shared = get(base, "/api/review?choice=d-second-table")["preview"]
    assert shared["table"] == "maintenance.repair_orders_shared" and len(shared["columns"]) == 11


@pytest.mark.parametrize("choice, marked", [
    ("a-name", 'name          = "repair_orders"'), ("b-tag", 'values = ["maintenance"]'),
    ("c-tag-internal", 'values = ["internal"]'), ("d-second-table", 'values = ["platform"]')])
def test_the_marked_line_is_the_one_that_decides(base, choice, marked):
    change = get(base, f"/api/review?choice={choice}")["change"]
    assert [change["lines"][n - 1].strip() for n in change["marks"]] == [marked]
    assert 10 <= len(change["lines"]) <= 30


def test_the_report_names_the_old_hand_grant(base):
    answer = get(base, "/api/review?choice=b-tag")
    assert answer["unchanged"] == ["Field service analyst"]
    assert "old grant made by hand" in json.dumps(answer["report"])


@pytest.mark.parametrize("path, status", [("/api/review?choice=../x", 422), ("/api/nothing", 404)])
def test_wrong_requests_are_refused(base, path, status):
    with pytest.raises(HTTPError) as error:
        get(base, path)
    assert error.value.code == status

"""The server: health, the one action, refusals, and text that stays text."""

import json
import threading
from http.client import HTTPConnection
from pathlib import Path

import pytest

from claimfix.app import make_server


@pytest.fixture(scope="module")
def port():
    server = make_server("127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()


def call(port, method, path, body=None):
    connection = HTTPConnection("127.0.0.1", port, timeout=30)
    connection.request(method, path, body)
    response = connection.getresponse()
    return response.status, response.read()


def test_health_and_page(port):
    assert call(port, "GET", "/health")[0] == 200
    status, page = call(port, "GET", "/")
    assert status == 200 and b"Check the six kinds" in page


def test_check_and_refusal(port):
    status, body = call(port, "POST", "/api/check", json.dumps({"choices": {}}))
    assert status == 200 and len(json.loads(body)["rows"]) == 6
    status, body = call(port, "POST", "/api/check", json.dumps({"choices": {"6": "none"}}))
    assert status == 409 and json.loads(body)["error"]


@pytest.mark.parametrize("body,status", [("nonsense", 422), ('{"choices": {"1": "maybe"}}', 422), ("x" * 5000, 413),
                                         ("[]", 422), ("[" * 900, 422)])
def test_bad_requests(port, body, status):
    assert call(port, "POST", "/api/check", body)[0] == status


@pytest.mark.parametrize("path", ["/../data.py", "/data/bills_working.json", "/%2e%2e/pyproject.toml"])
def test_only_the_page_is_served(port, path):
    assert call(port, "GET", path)[0] == 404


def test_record_text_is_never_markup():
    page = (Path(__file__).parents[1] / "src/claimfix/web/app.js").read_text()
    assert "innerHTML" not in page and "insertAdjacentHTML" not in page


def test_script_tag_in_a_note_stays_plain_text():
    from claimfix.data import load_bills
    from claimfix.report import show_bill

    bill = next(b for b in load_bills() if b["kind"] == 6)
    bill = json.loads(json.dumps(bill))
    bill["records"][0]["text"] = "<script>alert(1)</script> note"
    shown = show_bill(bill, {"no_support": True, "why": "x"})
    assert any("<script>alert(1)</script>" in "".join(p["text"] for p in r["parts"]) for r in shown["records"])

"""The one button, over real HTTP."""
import http.client
import json
import threading

import pytest

from dispute_form import app


@pytest.fixture(scope="module")
def server():
    httpd = app.make_server(0, "127.0.0.1")
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_address[1]
    httpd.shutdown()


def call(port, method, path, body=None, cookie=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    headers = {"Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    conn.request(method, path, json.dumps(body) if body is not None else None, headers)
    res = conn.getresponse()
    out = res.status, res.read().decode(), res.getheader("Set-Cookie")
    conn.close()
    return out


def test_health_and_page(server):
    assert call(server, "GET", "/health")[0] == 200
    status, page, _ = call(server, "GET", "/")
    assert status == 200 and "Read it and fill in the form" in page


def test_the_button_for_each_wording_and_filing_once(server):
    _, _, cookie = call(server, "GET", "/")
    cookie = cookie.split(";")[0]
    for wording, way in (("as_came", "question"), ("has_card", "alone"), ("son", "person")):
        status, body, _ = call(server, "POST", "/api/run", {"wording": wording}, cookie)
        data = json.loads(body)
        assert status == 200 and data["way"] == way and len(data["fields"]) == 7
        assert data["filing"]["already"] is False
    again = json.loads(call(server, "POST", "/api/run", {"wording": "son"}, cookie)[1])
    assert again["filing"]["already"] is True


def test_two_visitors_do_not_share_cases(server):
    first = call(server, "GET", "/")[2].split(";")[0]
    second = call(server, "GET", "/")[2].split(";")[0]
    a = json.loads(call(server, "POST", "/api/run", {"wording": "as_came"}, first)[1])
    b = json.loads(call(server, "POST", "/api/run", {"wording": "as_came"}, second)[1])
    assert a["filing"]["already"] is False and b["filing"]["already"] is False
    assert call(server, "GET", a["filing"]["link"], cookie=second)[0] == 404
    assert call(server, "GET", a["filing"]["link"], cookie=first)[0] == 200


def test_reset_brings_back_the_first_visit(server):
    cookie = call(server, "GET", "/")[2].split(";")[0]
    call(server, "POST", "/api/run", {"wording": "son"}, cookie)
    assert call(server, "POST", "/api/reset", {}, cookie)[0] == 200
    again = json.loads(call(server, "POST", "/api/run", {"wording": "son"}, cookie)[1])
    assert again["filing"]["already"] is False


def test_no_typed_text_is_taken(server):
    cookie = call(server, "GET", "/")[2].split(";")[0]
    assert call(server, "POST", "/api/run", {"wording": "write something"}, cookie)[0] == 422
    assert call(server, "POST", "/api/run", {"wording": "x" * 5000})[0] == 413
    assert call(server, "POST", "/claims/new", {"a": "b"})[0] == 403


def test_counts_and_wrong_case_pages(server):
    data = json.loads(call(server, "GET", "/api/count")[1])
    assert [g["messages"] for g in data["groups"]] == [80, 40]
    for group in data["groups"]:
        for wrong in group["wrong"]:
            status, page, _ = call(server, "GET", wrong["link"])
            assert status == 200 and "What would catch it" in page

"""The running server: health, one check, one approval, and what it turns away."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from reportforecast import server


@pytest.fixture(scope="module")
def base():
    httpd = server.make(("127.0.0.1", 0))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def call(base, path, body=None):
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(base + path, data=data), timeout=10) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def test_health_page_and_one_round(base):
    assert call(base, "/health")[0] == 200
    assert b"Which nightly reports" in call(base, "/")[1]
    status, body = call(base, "/api/check", {"choice": "partner", "approved": 0})
    assert status == 200 and json.loads(body)["proof"]["disagree"] == []
    status, body = call(base, "/api/approve", {"choice": "partner", "approved": 0})
    assert status == 200 and json.loads(body)["after_approval"]["steps"] == 1


def test_two_visitors_do_not_see_each_other(base):
    call(base, "/api/approve", {"choice": "tonight", "approved": 0})
    assert json.loads(call(base, "/api/check", {"choice": "tonight", "approved": 0})[1])["after_approval"] is None


@pytest.mark.parametrize(("path", "body", "status"), [
    ("/api/check", {"choice": "yesterday", "approved": 0}, 409),
    ("/api/check", {"choice": "partner", "approved": 99}, 409),
    ("/api/approve", {"choice": "none", "approved": 0}, 409),
    ("/api/check", b"not json", 400),
    ("/api/check", b"[1]", 400),
    ("/api/check", b"x" * 5000, 413),
    ("/api/other", {}, 404),
    ("/../pyproject.toml", None, 404),
    ("/data/certificates.json", None, 404),
])
def test_refusals(base, path, body, status):
    assert call(base, path, body)[0] == status

import json
import threading
import urllib.error
import urllib.request

import pytest

from freeorpaid.server import make_server


@pytest.fixture(scope="module")
def base():
    server = make_server("127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def get(url, method="GET"):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method=method), timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_pages_and_health(base):
    assert get(base + "/health")[0] == 200
    status, body = get(base + "/")
    assert status == 200 and b"Should this feature be free or paid?" in body
    assert get(base + "/app.js")[0] == 200 and get(base + "/style.css")[0] == 200


def test_ask_and_move(base):
    status, body = get(base + "/api/ask?feature=doubles")
    assert status == 200 and json.loads(body)["side"] == "free"
    status, body = get(base + "/api/move?feature=doubles")
    assert status == 200 and json.loads(body)["whole"] is False


@pytest.mark.parametrize(
    "path, want",
    [("/api/ask?feature=nope", 422), ("/api/move", 422), ("/../pyproject.toml", 404), ("/download/x", 404)],
)
def test_bad_requests(base, path, want):
    assert get(base + path)[0] == want


def test_nothing_can_be_written(base):
    assert get(base + "/api/move?feature=doubles", method="POST")[0] == 405


def test_source_download(base):
    status, body = get(base + "/download/lastgood-1.0.0-source.zip")
    assert status == 200 and body[:2] == b"PK"

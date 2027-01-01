import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from shelfcheck.web import MAX_BODY, Handler


@pytest.fixture(scope="module")
def address():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def send(url, body=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def ask(address, answers):
    status, body = send(f"{address}/api/run", json.dumps({"answers": answers}).encode())
    return status, json.loads(body)


def test_pages_and_health(address):
    for path in ("/", "/app.js", "/style.css", "/health", "/api/workings"):
        assert send(address + path)[0] == 200, path
    assert send(f"{address}/../engine.py")[0] == 404


def test_one_visitors_answer_does_not_reach_another_and_reset_is_the_first_visit(address):
    _, first = ask(address, {})
    top = first["questions"][0]
    _, mine = ask(address, {top["key"]: top["options"][0]["id"]})
    _, theirs = ask(address, {})
    assert mine["can_wait"] > first["can_wait"]
    for part in ("can_wait", "up_to", "questions", "products", "check"):
        assert theirs[part] == first[part]


def test_bad_requests_are_refused_without_a_gateway_status(address):
    url = f"{address}/api/run"
    assert send(url, b"not json")[0] == 400
    assert send(url, b'{"answers": [1]}')[0] == 400
    assert send(url, b"[" * 30000)[0] == 400
    assert send(url, b"x" * (MAX_BODY + 1))[0] in (413, None)
    assert ask(address, {"pair:nothing": "same"})[0] == 409

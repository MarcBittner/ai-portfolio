import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from oncall import server


@pytest.fixture(scope="module")
def base():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def call(base, path, sid, body=None):
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), headers={"X-Session": sid}, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_health_and_index(base):
    assert call(base, "/health", "abcdefgh01")[0] == 200
    html = urllib.request.urlopen(base + "/").read().decode()
    assert "On-call desk" in html and "Start the 2-minute guided walk" in html


def test_sessions_are_isolated_and_reset(base):
    a, b = "session-aaaa1111", "session-bbbb2222"
    call(base, "/api/ticket/T-1041/action", a, {"action": "fixport"})
    assert call(base, "/api/state", a)[1]["counts"]["mitigated"] == 1
    assert call(base, "/api/state", b)[1]["counts"]["mitigated"] == 0
    assert call(base, "/api/reset", a, {})[1]["counts"]["mitigated"] == 0


def test_errors_are_json(base):
    s = "session-cccc3333"
    assert call(base, "/api/ticket/T-9999", s)[0] == 404
    assert call(base, "/api/ticket/T-1041/action", s, {"action": "nope"})[0] == 400
    assert call(base, "/api/ticket/T-1041/draft", s, {})[0] == 409
    assert call(base, "/nothing", s)[0] == 404

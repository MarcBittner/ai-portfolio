import json
import threading
import urllib.error
import urllib.request

import pytest
from refusalreport import server


@pytest.fixture(scope="module")
def base():
    running = server.serve(0)
    threading.Thread(target=running.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{running.server_address[1]}"
    running.shutdown()


def call(url, body=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=10) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def test_health_page_and_start(base):
    assert call(base + "/health")[0] == 200
    assert b"Write the report" in call(base + "/")[1]
    start = json.loads(call(base + "/api/start")[1])
    assert sum(len(s["wordings"]) for s in start["situations"]) == 160


def test_the_three_settings_are_the_only_input(base):
    status, body = call(base + "/api/report", b'{"repair": "check"}')
    assert status == 200 and json.loads(body)["repair"] == "check"
    for bad in (b"", b"[]", b'{"repair": "x"}', b'{"repair": ["check"]}', b'{"repair": "check", "q": 1}',
                b"[" * 90, b"x" * 500):
        assert call(base + "/api/report", bad)[0] == 422, bad

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from bankbooks import server


@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.setenv("BANKBOOKS_STORE", str(tmp_path / "runs.db"))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def ask(url, body=None, method=None):
    data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def test_first_visit_repair_and_reset(base):
    assert ask(f"{base}/health")[0] == 200
    first = json.loads(ask(f"{base}/api/first")[1])
    assert first["status"] == "stopped" and "lines have no date" in first["stop"]["counts"]
    status, raw = ask(f"{base}/api/run", {"month": "2026-12", "repaired": True, "rule": 2})
    done = json.loads(raw)
    assert status == 200 and done["sentence"].startswith("The bank shows $")
    assert done["second"]["status"] == "done"
    assert json.loads(ask(f"{base}/api/reset", method="POST")[1])["status"] == "stopped"
    # One visitor's repair changes nothing for the next.
    assert json.loads(ask(f"{base}/api/first")[1])["status"] == "stopped"


@pytest.mark.parametrize("body", [
    {"month": "2026-10", "repaired": True, "rule": 2},
    {"month": "2026-12", "repaired": "yes", "rule": 2},
    {"month": "2026-12", "repaired": True, "rule": 5},
    {"month": "2026-12", "repaired": True, "rule": True},
    {"month": "2026-12", "repaired": True, "rule": 2, "sql": "DROP TABLE x"},
    {"month": ["2026-12"], "repaired": True, "rule": 2},
    [1], b"not json", b"[" * 150, b"x" * 5000,
])
def test_anything_else_is_refused(base, body):
    assert ask(f"{base}/api/run", body)[0] == 422


def test_no_other_address(base):
    assert ask(f"{base}/../pyproject.toml")[0] == 404
    assert ask(f"{base}/api/nothing", {})[0] == 404

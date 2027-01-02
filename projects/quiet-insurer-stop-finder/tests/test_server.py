import json
import threading
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from rulefinder import server


@pytest.fixture(scope="module")
def base():
    httpd = server.make_server(0, "127.0.0.1", warm=False)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_health_and_page(base):
    assert json.load(urlopen(f"{base}/health", timeout=5)) == {"status": "ok"}
    assert b"Find the change" in urlopen(base, timeout=5).read()


def test_a_day_that_is_not_offered_is_refused_and_can_be_followed_by_a_good_one(base):
    with pytest.raises(HTTPError) as error:
        urlopen(f"{base}/api/result?day=2026-11-03", timeout=30)
    assert error.value.code == 422
    assert json.load(urlopen(f"{base}/api/result?day=2026-11-02", timeout=30))["note"] is None


def test_files_outside_the_page_are_not_served(base):
    for path in ("/server.py", "/../rules.json", "/rules.json"):
        with pytest.raises(HTTPError):
            urlopen(base + path, timeout=5)

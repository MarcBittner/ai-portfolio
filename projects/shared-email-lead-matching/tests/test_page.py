import json
import threading
import urllib.error
import urllib.request

import pytest

from callpage.server import ROUTES, make_server


@pytest.fixture(scope="module")
def url():
    server = make_server(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def status(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_health_and_every_route_answer(url):
    assert status(url + "/health")[0] == 200
    for path, (file, _) in ROUTES.items():
        assert status(url + path)[0] == (200 if file.is_file() else 404), path


@pytest.mark.parametrize("path", ["/code/../server.py", "/%2e%2e/etc/passwd", "/code/wordpress", "/data/week1.json", "//etc/passwd"])
def test_nothing_else_is_served(url, path):
    assert status(url + path)[0] == 404


def test_results_are_the_ones_served(url):
    body = json.loads(status(url + "/results.json")[1])
    assert set(body["rules"]) == {"email", "phone", "either", "name"}

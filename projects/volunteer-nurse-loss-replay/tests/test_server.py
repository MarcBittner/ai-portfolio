"""The server over real requests, and what happens when a request is wrong."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from nurseloss.server import make_server


@pytest.fixture(scope="module")
def base():
    server = make_server(0, "127.0.0.1")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return r.status, r.read()


@pytest.mark.parametrize("path", ["/health", "/", "/app.js", "/style.css", "/api/behind", "/api/result"])
def test_pages_answer(base, path):
    assert get(base + path)[0] == 200


def test_a_change_that_is_not_in_the_menu_is_refused_and_the_next_request_works(base):
    with pytest.raises(urllib.error.HTTPError) as refused:
        get(base + "/api/result?change=sell_the_ship")
    assert refused.value.code == 422
    assert json.loads(get(base + "/api/result?change=one_form")[1])["change"] == "one_form"


@pytest.mark.parametrize("path", ["/truth.csv", "/data/set_b/truth.csv", "/../season.py", "/static/app.js"])
def test_nothing_else_is_served(base, path):
    with pytest.raises(urllib.error.HTTPError) as refused:
        get(base + path)
    assert refused.value.code == 404

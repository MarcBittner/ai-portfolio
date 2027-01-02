import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from pricecheck import testrun
from pricecheck.__main__ import Handler


@pytest.fixture(scope="module")
def address():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def get(url):
    with urllib.request.urlopen(url, timeout=10) as response:
        return response.status, response.read()


def test_health_and_page(address):
    assert get(address + "/health")[0] == 200
    assert b"Compare bank and books" in get(address + "/")[1]


def test_the_counts_on_the_page_are_the_ones_in_the_first_run_file(address):
    shown = json.loads(get(address + "/api/view?run=1")[1])["result"]["test"]
    saved = json.loads(testrun.FIRST_RUN.read_text())
    assert shown["counts"] == saved["counts"] and shown["wrong_cases"] == saved["wrong_cases"]
    assert shown["line"] == testrun.line(saved["counts"])


def test_the_visitors_choice_lives_in_the_address_only(address):
    def price(query):
        return json.loads(get(address + "/api/view?fund=heronsgate&run=1" + query)[1])["result"]["price"]

    assert (price(""), price("&c1=1"), price("&c1=2"), price("")) == ("$24.32", "$24.32", "$24.29", "$24.32")


@pytest.mark.parametrize("path", ["/api/view?fund=../x", "/../etc/passwd", "/api/view?" + "a" * 400])
def test_bad_addresses_are_refused(address, path):
    with pytest.raises(urllib.error.HTTPError) as error:
        get(address + path)
    assert 400 <= error.value.code < 500


def test_a_choice_that_does_not_exist_is_ignored(address):
    body = json.loads(get(address + "/api/view?run=1&c1=9&c7=2&c99=neither")[1])
    assert body["result"]["differences"][0]["chosen"] == ""

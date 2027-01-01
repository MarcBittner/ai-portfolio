import gzip
import http.client
import threading

import pytest

from rolloutcheck.server import make_server


@pytest.fixture(scope="module")
def port():
    server = make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()


def ask(port, path, method="GET", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(method, path, headers=headers or {})
    r = c.getresponse()
    return r.status, dict(r.getheaders()), r.read()


def test_health(port):
    assert ask(port, "/health")[0] == 200


def test_the_page_and_the_file_that_runs(port):
    status, _, body = ask(port, "/")
    assert status == 200 and b"Should it?" in body
    status, headers, _ = ask(port, "/check.mjs")
    assert status == 200 and headers["Content-Type"].startswith("text/javascript")


def test_the_week_reads_as_plain_json_lines(port):
    status, headers, body = ask(port, "/data/week.jsonl.gz", headers={"Accept-Encoding": "gzip"})
    assert status == 200 and headers["Content-Encoding"] == "gzip"
    assert gzip.decompress(body).startswith(b'{"name":')
    status, headers, body = ask(port, "/data/week.jsonl.gz")
    assert "Content-Encoding" not in headers and body.startswith(b'{"name":')


@pytest.mark.parametrize("path", ["/nope", "/../server.py", "/%2e%2e/server.py", "/data/../../server.py", "//etc/passwd"])
def test_only_the_listed_files(port, path):
    assert ask(port, path)[0] == 404


def test_nothing_can_be_sent(port):
    assert ask(port, "/", method="POST")[0] in (405, 501)

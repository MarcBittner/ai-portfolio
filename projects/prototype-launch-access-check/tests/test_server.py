import gzip

import pytest
from fastapi.testclient import TestClient

from launchcheck.main import create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "assets" / "a.wasm").write_bytes(b"raw")
    (tmp_path / "assets" / "a.wasm.gz").write_bytes(gzip.compress(b"raw"))
    (tmp_path / "assets" / "ext.tar.gz").write_bytes(b"archive")
    (tmp_path.parent / "secret.txt").write_text("outside")
    return TestClient(create_app(tmp_path))


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert page.text == "<h1>page</h1>"
    assert page.headers["cache-control"] == "no-cache"
    assert "connect-src 'self'" in page.headers["content-security-policy"]


def test_packed_copy_goes_only_to_who_can_read_it(client):
    packed = client.get("/assets/a.wasm", headers={"accept-encoding": "gzip"})
    assert (packed.headers["content-encoding"], packed.content) == ("gzip", b"raw")
    plain = client.get("/assets/a.wasm", headers={"accept-encoding": "identity"})
    assert "content-encoding" not in plain.headers
    assert (plain.content, plain.headers["content-type"]) == (b"raw", "application/wasm")


def test_archive_without_an_original_is_sent_as_it_is(client):
    answer = client.get("/assets/ext.tar.gz")
    assert (answer.content, "content-encoding" in answer.headers) == (b"archive", False)
    assert client.get("/assets/a.wasm.gz").status_code == 404


@pytest.mark.parametrize("path", ["/nope", "/../secret.txt", "/%2e%2e/secret.txt", "/assets/%2e%2e/%2e%2e/secret.txt", "/assets"])
def test_nothing_outside_the_built_page_is_served(client, path):
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("path", ["/", "/health", "/assets/a.wasm", "/anything"])
def test_no_route_takes_data(client, method, path):
    assert client.request(method, path, content=b"create table a (id int)").status_code == 405


def test_a_wrong_address_shows_the_way_back(client):
    answer = client.get("/nope")
    assert (answer.status_code, answer.headers["content-type"]) == (404, "text/html; charset=utf-8")
    assert '<a href="/">' in answer.text and "nope" not in answer.text

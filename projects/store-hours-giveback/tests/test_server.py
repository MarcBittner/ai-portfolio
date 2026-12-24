import pytest
from fastapi.testclient import TestClient

from giveback.main import create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>page</title>")
    (tmp_path / "assets" / "index-abc.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health_answers(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_a_new_release_reaches_open_browsers(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/index-abc.js").headers["cache-control"]


def test_a_missing_file_is_not_cached_or_a_crash(client):
    gone = client.get("/assets/index-old.js")
    assert gone.status_code == 404
    assert gone.headers["cache-control"] == "no-cache"


def test_files_outside_the_page_are_not_served(client):
    assert client.get("/..%2f..%2fetc%2fpasswd").status_code == 404


def test_the_page_may_only_talk_to_its_own_server(client):
    assert "default-src 'self'" in client.get("/").headers["content-security-policy"]


def test_health_answers_even_without_a_built_page(tmp_path):
    assert TestClient(create_app(tmp_path / "nothing")).get("/health").status_code == 200


def test_a_wrong_address_shows_the_way_back(client):
    gone = client.get("/no-such-page")
    assert gone.status_code == 404
    assert gone.headers["content-type"].startswith("text/html")
    assert '<a href="/">' in gone.text

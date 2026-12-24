import pytest
from fastapi.testclient import TestClient

from exhibitplanner.main import create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>planner</title>")
    (tmp_path / "404.html").write_text("<a href=/>Open the planner</a>")
    (tmp_path / "assets" / "app-1a2b.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_is_always_checked_again_but_built_files_are_kept(client):
    page = client.get("/")
    assert "planner" in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/app-1a2b.js").headers["cache-control"]


def test_missing_file_is_a_404_that_is_not_kept(client):
    missing = client.get("/assets/old.js")
    assert missing.status_code == 404
    assert missing.headers["cache-control"] == "no-cache"


def test_wrong_address_shows_the_way_back(client):
    lost = client.get("/nope")
    assert lost.status_code == 404
    assert "Open the planner" in lost.text


def test_page_may_not_send_data_elsewhere(client):
    assert "connect-src 'self'" in client.get("/").headers["content-security-policy"]


def test_nothing_accepts_a_visitors_data(client):
    assert client.post("/", content="x").status_code == 405

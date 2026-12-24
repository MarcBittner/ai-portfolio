import importlib

import pytest
from fastapi.testclient import TestClient

from badgerun import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>Badge run check</title>")
    (tmp_path / "assets" / "a.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    yield TestClient(importlib.reload(main).app)
    monkeypatch.delenv("WEB_DIST")
    importlib.reload(main)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_is_checked_again_and_assets_are_kept(client):
    page = client.get("/")
    assert "Badge run check" in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    assert client.get("/assets/gone.js").headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
@pytest.mark.parametrize("path", ["/", "/upload", "/api/files", "/health"])
def test_no_address_takes_a_guest_list(client, method, path):
    assert client.request(method, path, content=b"Name,Email\n").status_code in (404, 405)


def test_the_page_may_only_talk_to_its_own_server(client):
    assert "connect-src 'self'" in client.get("/").headers["content-security-policy"]

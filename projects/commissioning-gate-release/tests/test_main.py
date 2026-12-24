import importlib

import pytest
from fastapi.testclient import TestClient

from gaterelease import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>page</title>")
    (tmp_path / "assets" / "app-1.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    yield TestClient(importlib.reload(main).app)
    monkeypatch.undo()
    importlib.reload(main)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_a_new_release_is_seen_at_once_and_old_assets_are_not_kept_as_missing(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/app-1.js").headers["cache-control"]
    gone = client.get("/assets/app-0.js")
    assert gone.status_code == 404 and gone.headers["cache-control"] == "no-cache"


def test_the_page_can_only_talk_to_its_own_server_which_takes_no_data(client):
    assert "connect-src 'self'" in client.get("/").headers["content-security-policy"]
    assert client.post("/", content="plan").status_code == 405


def test_starts_without_a_built_page(monkeypatch):
    monkeypatch.setenv("WEB_DIST", "/nowhere")
    assert TestClient(importlib.reload(main).app).get("/health").status_code == 200
    monkeypatch.undo()
    importlib.reload(main)

import importlib
from pathlib import Path

from fastapi.testclient import TestClient


def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "assets" / "a-1.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    from splitplan import main

    return TestClient(importlib.reload(main).app)


def test_health_page_and_caching(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    assert c.get("/health").json() == {"status": "ok"}
    page = c.get("/")
    assert "page" in page.text and page.headers["cache-control"] == "no-cache"
    assert "immutable" in c.get("/assets/a-1.js").headers["cache-control"]


def test_a_missing_file_is_not_cached(tmp_path, monkeypatch):
    missing = client(tmp_path, monkeypatch).get("/assets/gone.js")
    assert missing.status_code == 404 and missing.headers["cache-control"] == "no-cache"


def test_a_wrong_address_shows_the_way_back(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    page = Path(__file__).parents[1] / "web" / "public" / "404.html"
    (tmp_path / "404.html").write_text(page.read_text())
    lost = c.get("/nope")
    assert lost.status_code == 404 and '<a href="/">' in lost.text

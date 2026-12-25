import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def web(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>desk</title>")
    (tmp_path / "assets" / "app-1a2b.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    import releasedesk.main
    return TestClient(importlib.reload(releasedesk.main).app)


def test_health_and_page(web):
    assert web.get("/health").json() == {"status": "ok"}
    page = web.get("/")
    assert page.status_code == 200 and page.headers["cache-control"] == "no-cache"


def test_only_named_assets_are_kept_by_browsers(web):
    assert "immutable" in web.get("/assets/app-1a2b.js").headers["cache-control"]
    missing = web.get("/assets/app-old.js")
    assert missing.status_code == 404 and missing.headers["cache-control"] == "no-cache"
    assert web.get("/../pyproject.toml").status_code == 404

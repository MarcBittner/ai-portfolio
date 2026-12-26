import importlib
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>page</title>")
    (tmp_path / "assets" / "a1.js").write_text("1")
    shutil.copy(Path(__file__).parents[1] / "web" / "public" / "404.html", tmp_path)
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    sys.modules.pop("hiringpace.main", None)
    return TestClient(importlib.import_module("hiringpace.main").app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_is_checked_again_and_named_assets_are_kept(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a1.js").headers["cache-control"]


def test_a_missing_asset_is_not_kept(client):
    answer = client.get("/assets/gone.js")
    assert answer.status_code == 404
    assert answer.headers["cache-control"] == "no-cache"


def test_a_wrong_address_leads_back_to_the_page(client):
    answer = client.get("/nowhere")
    assert answer.status_code == 404
    assert 'href="/"' in answer.text


def test_the_browser_may_not_send_the_plan_elsewhere(client):
    assert "default-src 'self'" in client.get("/").headers["content-security-policy"]
    assert client.post("/", content="plan").status_code == 405


def test_says_what_to_do_without_a_build(tmp_path, monkeypatch):
    monkeypatch.setenv("WEB_DIST", str(tmp_path / "none"))
    sys.modules.pop("hiringpace.main", None)
    with pytest.raises(RuntimeError, match="npm run build"):
        importlib.import_module("hiringpace.main")

import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>Stale cell hunt</title>")
    (tmp_path / "assets" / "worker-1.js").write_text("onmessage = () => {}")
    (tmp_path / "assets" / "sql-1.wasm").write_bytes(b"\0asm")
    monkeypatch.setenv("STATIC_DIR", str(tmp_path))
    import stalecell.main
    return TestClient(importlib.reload(stalecell.main).app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_is_checked_again_and_built_files_are_kept(client):
    page = client.get("/")
    assert page.status_code == 200 and "Stale cell hunt" in page.text
    assert page.headers["cache-control"] == "no-cache"
    script = client.get("/static/assets/worker-1.js")
    assert "immutable" in script.headers["cache-control"]
    assert "javascript" in script.headers["content-type"]
    assert client.get("/static/assets/sql-1.wasm").headers["content-type"] == "application/wasm"


def test_typed_code_cannot_call_another_server(client):
    for path in ("/", "/static/assets/worker-1.js"):
        policy = client.get(path).headers["content-security-policy"]
        assert "connect-src 'self'" in policy and "default-src 'none'" in policy


def test_link_previews_may_ask_for_the_head_only(client):
    assert client.head("/").status_code == 200


def test_missing_page(client):
    assert client.get("/nowhere").json() == {"error": "There is nothing at this address."}
    page = client.get("/nowhere", headers={"accept": "text/html"})
    assert page.status_code == 404 and "Open the stale cell hunt" in page.text
    assert client.get("/static/assets/old.js").headers["cache-control"] == "no-cache"

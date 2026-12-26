import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "samples").mkdir()
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>page</title>")
    (tmp_path / "assets" / "index-abc.js").write_text("1")
    (tmp_path / "samples" / "a.pcap").write_bytes(b"\xd4\xc3\xb2\xa1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    import importlib

    from lossfinder import main

    return TestClient(importlib.reload(main).app)


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    page = client.get("/")
    assert "page" in page.text
    assert page.headers["cache-control"] == "private, no-store"


def test_captures_are_not_cached_by_anyone(client):
    got = client.get("/samples/a.pcap")
    assert got.content == b"\xd4\xc3\xb2\xa1"
    assert got.headers["cache-control"] == "private, no-store"
    assert "immutable" in client.get("/assets/index-abc.js").headers["cache-control"]


def test_the_server_takes_no_files_and_the_page_may_talk_to_nobody_else(client):
    for path in ("/", "/samples/a.pcap", "/upload"):
        assert client.post(path, content=b"x").status_code == 405
    assert "connect-src 'self'" in client.get("/").headers["content-security-policy"]


def test_unknown_paths_and_climbing_out_answer_404(client):
    assert client.get("/nothing").status_code == 404
    assert client.get("/samples/%2e%2e/%2e%2e/etc/passwd").status_code == 404
    assert client.get("/assets/missing.js").headers["cache-control"] == "private, no-store"

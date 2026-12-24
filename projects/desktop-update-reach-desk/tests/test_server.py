import importlib

from fastapi.testclient import TestClient


def client(monkeypatch, tmp_path):
    (tmp_path / "index.html").write_text("<title>desk</title>")
    (tmp_path / "samples").mkdir()
    (tmp_path / "samples" / "setup.exe").write_bytes(b"MZ\x00\xff")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    from reachdesk import main

    return TestClient(importlib.reload(main).app)


def test_health_and_page(monkeypatch, tmp_path):
    c = client(monkeypatch, tmp_path)
    assert c.get("/health").json() == {"status": "ok"}
    page = c.get("/")
    assert "desk" in page.text and "default-src 'self'" in page.headers["content-security-policy"]


def test_sample_bytes_arrive_unchanged(monkeypatch, tmp_path):
    assert client(monkeypatch, tmp_path).get("/samples/setup.exe").content == b"MZ\x00\xff"


def test_nothing_can_be_uploaded_or_read_outside(monkeypatch, tmp_path):
    c = client(monkeypatch, tmp_path)
    assert c.post("/samples/setup.exe", content=b"x").status_code == 405
    assert c.get("/%2e%2e/%2e%2e/etc/passwd").status_code == 404

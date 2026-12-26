import importlib

from fastapi.testclient import TestClient

from promise import main


def test_health_and_page(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<p>page</p>")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    client = TestClient(importlib.reload(main).app)
    assert client.get("/health").json() == {"ok": True}
    assert "page" in client.get("/").text
    assert client.get("/nothing-here").status_code == 404

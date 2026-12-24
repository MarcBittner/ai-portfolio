import importlib

from fastapi.testclient import TestClient


def test_serves_the_page_and_health(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "a.js").write_text("1")
    (tmp_path / "index.html").write_text("<title>desk</title>")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    import rerundesk.main as main

    client = TestClient(importlib.reload(main).app)
    assert client.get("/health").json() == {"ok": True}
    assert "desk" in client.get("/").text and client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/assets/a.js").status_code == 200
    assert client.get("/assets/none.js").status_code == 404 and client.get("/none.csv").status_code == 404
    for name in ("a.csv", "a.xlsx", "a.pdf", "a.zip", "a.png"):  # the server makes no files; a miss must not be kept either
        assert client.get("/" + name).headers["cache-control"] == "private, no-store"
    assert client.get("/old/link", follow_redirects=False).headers["location"] == "/"

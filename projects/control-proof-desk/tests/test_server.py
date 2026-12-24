import importlib

from fastapi.testclient import TestClient


def client(monkeypatch, tmp_path):
    (tmp_path / "index.html").write_text("<title>desk</title>")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    from proofdesk import main
    return TestClient(importlib.reload(main).app)


def test_health_and_page(monkeypatch, tmp_path):
    c = client(monkeypatch, tmp_path)
    assert c.get("/health").json() == {"status": "ok"}
    assert "desk" in c.get("/").text
    assert c.get("/nothing-here").status_code == 404


def test_browser_is_told_not_to_send_records_anywhere(monkeypatch, tmp_path):
    policy = client(monkeypatch, tmp_path).get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy and "form-action 'none'" in policy


def test_server_takes_no_upload(monkeypatch, tmp_path):
    c = client(monkeypatch, tmp_path)
    assert c.post("/", content=b"person_id,name").status_code == 405
    assert c.put("/people", content=b"x").status_code == 405

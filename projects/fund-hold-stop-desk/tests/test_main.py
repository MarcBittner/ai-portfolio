import importlib

import pytest
from fastapi.testclient import TestClient

from fundhold import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>desk</title>")
    (tmp_path / "assets" / "app-1a2b.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    return TestClient(importlib.reload(main).app)


def test_health_says_whether_there_is_a_page_to_serve(client, tmp_path):
    assert client.get("/health").status_code == 200
    (tmp_path / "index.html").unlink()
    assert client.get("/health").status_code == 500


def test_the_page_is_never_stale_and_its_files_are_kept(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/app-1a2b.js").headers["cache-control"]
    assert client.get("/assets/gone.js").headers["cache-control"] == "no-cache"


def test_the_browser_may_send_nothing_out(client):
    policy = client.get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy and "form-action 'none'" in policy


def test_a_wrong_address_leads_back_and_files_outside_stay_hidden(client):
    r = client.get("/nothing")
    assert r.status_code == 404 and "Open the desk" in r.text and "width=device-width" in r.text
    assert client.get("/..%2f..%2fetc%2fpasswd").status_code == 404
    assert client.post("/").status_code == 405

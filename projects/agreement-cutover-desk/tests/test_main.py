from fastapi.testclient import TestClient

from cutoverdesk.main import create_app


def client(tmp_path):
    (tmp_path / "index.html").write_text("<title>desk</title>")
    return TestClient(create_app(tmp_path))


def test_health_and_page(tmp_path):
    c = client(tmp_path)
    assert c.get("/health").json() == {"status": "ok"}
    assert "desk" in c.get("/").text
    assert c.get("/missing").status_code == 404


def test_the_browser_may_not_send_extracts_anywhere(tmp_path):
    r = client(tmp_path).get("/")
    assert "connect-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-cache"


def test_health_answers_without_a_built_screen(tmp_path):
    assert TestClient(create_app(tmp_path / "none")).get("/health").status_code == 200

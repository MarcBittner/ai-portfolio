from fastapi.testclient import TestClient

from lockout.main import create_app


def client(tmp_path):
    (tmp_path / "index.html").write_text("<title>page</title>")
    return TestClient(create_app(tmp_path))


def test_health(tmp_path):
    assert client(tmp_path).get("/health").json() == {"status": "ok"}


def test_the_page_may_not_send_anything_anywhere(tmp_path):
    response = client(tmp_path).get("/")
    assert "page" in response.text
    assert "connect-src 'none'" in response.headers["content-security-policy"]
    assert "form-action 'none'" in response.headers["content-security-policy"]


def test_an_unknown_address_leads_back_to_the_page(tmp_path):
    response = client(tmp_path).get("/nothing-here")
    assert response.status_code == 404
    assert 'href="/"' in response.text
    assert "connect-src 'none'" in response.headers["content-security-policy"]

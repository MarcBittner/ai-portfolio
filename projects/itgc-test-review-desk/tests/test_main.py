import pytest
from fastapi.testclient import TestClient

from reviewdesk.main import create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>desk</title>")
    (tmp_path / "assets" / "a.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_the_page_may_not_send_anything_out(client):
    policy = client.get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy and "form-action 'none'" in policy


def test_an_unknown_address_leads_back_to_the_desk(client, tmp_path):
    (tmp_path / "404.html").write_text('<a href="/">desk</a>')
    response = client.get("/nope")
    assert response.status_code == 404 and 'href="/"' in response.text


def test_there_is_nowhere_to_post_a_file(client):
    assert client.post("/", content=b"employee_id,left_on").status_code == 405


def test_only_hashed_assets_are_cached(client):
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    assert client.get("/").headers["cache-control"] == "no-cache"
    missing = client.get("/assets/gone.js")
    assert missing.status_code == 404 and missing.headers["cache-control"] == "no-cache"

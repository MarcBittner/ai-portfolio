import pytest
from fastapi.testclient import TestClient

from wavedesk.main import create_app


@pytest.fixture
def client(tmp_path):
    web = tmp_path / "dist"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<title>desk</title>")
    (web / "assets" / "index-abc.js").write_text("1")
    (tmp_path / "secret.txt").write_text("no")
    return TestClient(create_app(web))


def test_health_does_not_need_the_built_page(tmp_path):
    assert TestClient(create_app(tmp_path / "absent")).get("/health").status_code == 200


def test_page_is_always_checked_again_and_hashed_files_are_kept(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/index-abc.js").headers["cache-control"]
    assert client.get("/assets/gone.js").headers["cache-control"] == "no-cache"


def test_the_browser_may_not_send_files_to_another_host(client):
    assert "connect-src 'self'" in client.get("/").headers["content-security-policy"]


@pytest.mark.parametrize("path", ["/%2e%2e/secret.txt", "/..%2fsecret.txt", "/assets/%2e%2e/%2e%2e/secret.txt"])
def test_nothing_outside_the_page_is_served(client, path):
    assert client.get(path).status_code == 404


def test_the_server_takes_no_uploads(client):
    assert client.post("/", content="serial,model").status_code == 405

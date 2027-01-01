import pytest
from fastapi.testclient import TestClient

from proofdesk.main import create_app


@pytest.fixture
def client(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<title>desk</title>")
    (dist / "assets" / "app-1a2b.js").write_text("1")
    (tmp_path / "secret.txt").write_text("outside the site")
    return TestClient(create_app(dist))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_is_checked_again_and_assets_are_kept(client):
    page = client.get("/")
    assert "desk" in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert "immutable" in client.get("/assets/app-1a2b.js").headers["cache-control"]


def test_a_missing_asset_is_not_cached(client):
    gone = client.get("/assets/app-old.js")
    assert gone.status_code == 404
    assert gone.headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("path", ["/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt", "/assets/%2e%2e/%2e%2e/secret.txt"])
def test_no_file_outside_the_site(client, path):
    assert "outside" not in client.get(path).text


def test_the_server_takes_no_data(client):
    assert client.post("/", content="id,name").status_code == 405

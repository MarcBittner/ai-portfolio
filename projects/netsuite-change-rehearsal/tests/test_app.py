import pytest
from fastapi.testclient import TestClient

from changerehearsal.main import create_app


@pytest.fixture
def client(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<title>page</title>")
    (dist / "assets" / "index-a1.js").write_text("1")
    (dist / "assets" / "rehearse.worker-b2.js").write_text("2")
    (tmp_path / "secret.txt").write_text("secret")
    return TestClient(create_app(dist))


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "page" in client.get("/").text
    assert client.get("/").headers["cache-control"] == "no-cache"


def test_health_fails_without_a_built_page(tmp_path):
    assert TestClient(create_app(tmp_path)).get("/health").status_code == 503


def test_the_script_worker_cannot_open_connections_and_the_page_cannot_eval(client):
    worker = client.get("/assets/rehearse.worker-b2.js").headers["content-security-policy"]
    page = client.get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in worker and "unsafe-eval" in worker
    assert "unsafe-eval" not in page
    assert "unsafe-eval" not in client.get("/assets/index-a1.js").headers["content-security-policy"]


@pytest.mark.parametrize("path", ["/nope", "/assets/", "/%2e%2e/secret.txt", "/..%2fsecret.txt", "/assets/nope.js"])
def test_unknown_or_outside_paths_are_not_found(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert "secret" not in response.text

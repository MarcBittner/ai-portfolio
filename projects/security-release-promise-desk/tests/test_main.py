import pytest
from fastapi.testclient import TestClient

from promisedesk.main import create_app


@pytest.fixture
def dist(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>Release promises</title>")
    (tmp_path / "assets" / "app-1.js").write_text("export {}")
    return tmp_path


def test_health_page_and_files(dist):
    client = TestClient(create_app(dist))
    assert client.get("/health").json() == {"status": "ok"}
    assert "Release promises" in client.get("/").text
    assert client.get("/assets/app-1.js").status_code == 200


def test_only_hashed_files_are_kept_by_the_browser(dist):
    client = TestClient(create_app(dist))
    assert "immutable" in client.get("/assets/app-1.js").headers["cache-control"]
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/assets/gone.js").headers["cache-control"] == "no-cache"


def test_nothing_outside_the_built_files_is_served(dist):
    (dist / "secret.txt").write_text("no")
    client = TestClient(create_app(dist))
    for path in ("/secret.txt", "/assets/../secret.txt", "/assets/%2e%2e/secret.txt"):
        answer = client.get(path)
        assert answer.status_code == 404
        assert 'href="/"' in answer.text


def test_health_fails_when_the_page_was_never_built(tmp_path):
    client = TestClient(create_app(tmp_path))
    assert client.get("/health").status_code == 500

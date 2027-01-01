import pytest
from fastapi.testclient import TestClient

from fixplan.main import create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>Fix plan by open route</title>")
    (tmp_path / "assets" / "app-abc.js").write_text("1")
    (tmp_path.parent / "secret.txt").write_text("secret")
    return TestClient(create_app(tmp_path))


def test_page_may_not_send_what_the_reader_pastes(client):
    page = client.get("/")
    policy = page.headers["content-security-policy"]
    assert page.status_code == 200
    assert "connect-src 'none'" in policy
    assert "form-action 'none'" in policy
    assert "default-src 'none'" in policy
    assert "unsafe" not in policy


def test_page_is_checked_again_and_its_named_files_are_kept(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/app-abc.js").headers["cache-control"]


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("path", ["/nothing", "/assets/nothing.js", "/assets/..%2f..%2fsecret.txt", "/docs", "/openapi.json"])
def test_unknown_address_is_a_plain_404(client, path):
    answer = client.get(path)
    assert answer.status_code == 404
    assert "secret" not in answer.text
    assert "Open the plan" in answer.text
    assert "connect-src 'none'" in answer.headers["content-security-policy"]


def test_link_previews_may_ask_for_the_head_only(client):
    assert client.head("/").status_code == 200
    assert client.head("/health").status_code == 200


@pytest.mark.parametrize("path", ["/", "/health", "/assets/app-abc.js"])
def test_server_takes_nothing_in(client, path):
    assert client.post(path, content="x").status_code == 405

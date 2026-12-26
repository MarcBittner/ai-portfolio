from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mondayplan.main import create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>Managed SOC Monday plan</title>")
    (tmp_path / "assets" / "index-abc.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_may_not_send_data_anywhere(client):
    policy = client.get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy
    assert "form-action 'none'" in policy


def test_server_takes_no_data(client):
    assert client.post("/", content="id,client").status_code == 405
    assert client.post("/health", content="x").status_code == 405


def test_new_release_is_seen_at_once_and_hashed_files_are_kept(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/index-abc.js").headers["cache-control"]
    assert client.get("/assets/gone.js").headers["cache-control"] == "no-cache"


def test_unknown_address_leads_back_to_the_page(tmp_path):
    (tmp_path / "404.html").write_text((Path(__file__).parents[1] / "web" / "public" / "404.html").read_text())
    answer = TestClient(create_app(tmp_path)).get("/nope")
    assert answer.status_code == 404
    assert 'href="/"' in answer.text


def test_starts_without_a_built_page(tmp_path):
    bare = TestClient(create_app(tmp_path / "missing"))
    assert bare.get("/health").status_code == 200
    assert bare.get("/").status_code == 404

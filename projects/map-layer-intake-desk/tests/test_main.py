import pytest
from fastapi.testclient import TestClient

from intakedesk.main import create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>Map layer intake desk</title>" + " " * 2000)
    (tmp_path / "assets" / "index-abc.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_is_checked_again_and_hashed_files_are_kept(client):
    page = client.get("/")
    assert "Map layer intake desk" in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert page.headers["content-encoding"] == "gzip"
    assert "immutable" in client.get("/assets/index-abc.js").headers["cache-control"]


def test_a_missing_file_is_a_404_and_is_not_kept(client):
    gone = client.get("/assets/old-build.js")
    assert gone.status_code == 404
    assert gone.headers["cache-control"] == "no-cache"


def test_only_this_origin_may_be_contacted(client):
    assert "connect-src 'self'" in client.get("/").headers["content-security-policy"]


def test_no_path_leaves_the_folder(client):
    assert client.get("/..%2f..%2fetc/passwd").status_code == 404

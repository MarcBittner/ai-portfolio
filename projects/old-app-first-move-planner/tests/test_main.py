import pytest
from fastapi.testclient import TestClient

from firstmove import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>First move</title>")
    (tmp_path / "assets" / "a.js").write_text("1")
    monkeypatch.setattr(main, "DIST", tmp_path)
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("path", ["/", "/index.html", "/any/page"])
def test_the_page_may_not_open_connections(client, path):
    r = client.get(path)
    assert r.status_code == 200 and "connect-src 'none'" in r.headers["content-security-policy"]


def test_assets_last_and_missing_files_do_not(client):
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    r = client.get("/log.csv")
    assert r.status_code == 404 and r.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("path", ["/%2e%2e/%2e%2e/etc/passwd", "/" + "a" * 5000, "/%00"])
def test_strange_paths_do_not_break_it(client, path):
    assert client.get(path).status_code in (200, 404)
    assert "root:" not in client.get(path).text


def test_a_page_that_is_not_built_says_so(client, tmp_path):
    (tmp_path / "index.html").unlink()
    assert "npm run build" in client.get("/").json()["detail"]

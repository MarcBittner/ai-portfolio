import pytest
from fastapi.testclient import TestClient

from switchplan import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<title>plan</title>")
    (dist / "assets" / "a.js").write_text("1")
    (tmp_path / "secret.txt").write_text("no")
    monkeypatch.setattr(main, "DIST", dist)
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").status_code == 200


def test_link_checkers_get_an_answer(client):
    assert client.head("/").status_code == 200


def test_page_is_checked_again_and_assets_are_kept(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]


@pytest.mark.parametrize("path", ["/log.csv", "/x.pdf", "/..%2fsecret.txt", "/%00.png", "/" + "a" * 5000 + ".csv"])
def test_missing_files_are_never_kept_by_a_cache(client, path):
    r = client.get(path)
    assert r.status_code == 404
    assert r.headers["cache-control"] == "private, no-store"


def test_unbuilt_page_says_what_to_do(client, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DIST", tmp_path / "none")
    assert "npm run build" in client.get("/").json()["detail"]

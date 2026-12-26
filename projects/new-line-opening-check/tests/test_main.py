import pytest
from fastapi.testclient import TestClient

from linegate import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>Line</title>")
    (tmp_path / "assets" / "a.js").write_text("1")
    (tmp_path / "secret.txt").write_text("secret")
    monkeypatch.setattr(main, "DIST", tmp_path)
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_the_page_may_not_send_anything(client):
    r = client.get("/")
    assert r.status_code == 200 and "connect-src 'none'" in r.headers["content-security-policy"]


def test_a_built_file_may_be_kept(client):
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]


STRANGE = ["/site.csv", "/assets/none.js", "/secret.txt", "/assets/..%2fsecret.txt", "/%2e%2e/etc/passwd", "/" + "a" * 5000, "/%00"]


@pytest.mark.parametrize("path", STRANGE)
def test_other_addresses_give_a_plain_404(client, path):
    r = client.get(path)
    assert r.status_code == 404 and "secret" not in r.text and r.headers["cache-control"] == "private, no-store"


def test_a_page_that_is_not_built_says_so(client, tmp_path):
    (tmp_path / "index.html").unlink()
    assert "npm run build" in client.get("/").json()["detail"]


def test_a_wrong_address_leads_back_to_the_page(client):
    r = client.get("/wrong")
    assert r.status_code == 404 and r.headers["content-type"].startswith("text/html") and 'href="/"' in r.text


@pytest.mark.parametrize("name", ["note.csv", "note.xlsx", "note.pdf", "site.zip", "map.png"])
def test_a_file_name_is_never_kept_by_a_cache(client, name):
    assert client.get(f"/{name}").headers["cache-control"] == "private, no-store"


def test_head_answers_like_get(client):
    assert client.head("/").status_code == 200 and client.head("/wrong").status_code == 404

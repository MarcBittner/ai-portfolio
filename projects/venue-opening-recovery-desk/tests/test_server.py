from pathlib import Path

from fastapi.testclient import TestClient

from openingdesk.main import create_app


def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>desk</title>")
    (tmp_path / "assets" / "app-1a2b.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health_answers_before_the_page_exists(tmp_path):
    assert TestClient(create_app(tmp_path / "missing")).get("/health").json() == {"status": "ok"}


def test_page_stays_fresh_and_assets_are_kept(tmp_path):
    c = client(tmp_path)
    assert "desk" in c.get("/").text
    assert c.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in c.get("/assets/app-1a2b.js").headers["cache-control"]


def test_a_wrong_address_leads_back_to_the_page():
    c = TestClient(create_app(Path(__file__).parents[1] / "web" / "public"))
    gone = c.get("/no-such-page")
    assert gone.status_code == 404
    assert '<a href="/">' in gone.text


def test_files_outside_the_page_are_not_served(tmp_path):
    (tmp_path / "secret.txt").write_text("no")
    dist = tmp_path / "dist"
    dist.mkdir()
    c = TestClient(create_app(dist))
    assert c.get("/..%2fsecret.txt").status_code == 404
    assert c.get("/assets/gone.js").status_code == 404

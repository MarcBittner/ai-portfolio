from fastapi.testclient import TestClient

from estimatedesk.main import create_app


def built(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "assets" / "app.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_page_assets_and_health(tmp_path):
    client = built(tmp_path)
    assert client.get("/health").json() == {"status": "ok"}
    assert "page" in client.get("/").text
    assert client.get("/assets/app.js").status_code == 200


def test_health_is_not_ok_without_the_built_page(tmp_path):
    assert TestClient(create_app(tmp_path)).get("/health").status_code == 409


def test_page_is_revalidated_after_a_new_release(tmp_path):
    assert built(tmp_path).get("/").headers["cache-control"] == "no-cache"


def test_nothing_accepts_a_visitors_figures(tmp_path):
    assert built(tmp_path).post("/", content="program,manager").status_code == 405


def test_a_wrong_address_shows_the_way_back(tmp_path):
    answer = built(tmp_path).get("/program/p1")
    assert answer.status_code == 404
    assert answer.headers["content-type"].startswith("text/html")
    assert 'href="/"' in answer.text


def test_link_checkers_may_ask_for_the_head_only(tmp_path):
    assert built(tmp_path).head("/").status_code == 200

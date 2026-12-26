from fastapi.testclient import TestClient

from firmplanner.main import create_app


def client(tmp_path):
    (tmp_path / "index.html").write_text("<title>page</title>")
    return TestClient(create_app(tmp_path), follow_redirects=False)


def test_health_answers_without_a_built_page(tmp_path):
    assert TestClient(create_app(tmp_path / "missing")).get("/health").json() == {"ok": True}


def test_page_is_served_and_a_mistyped_address_leads_to_it(tmp_path):
    c = client(tmp_path)
    assert "page" in c.get("/").text
    answer = c.get("/plan/7")
    assert (answer.status_code, answer.headers["location"]) == (307, "/")


def test_missing_asset_is_a_404_and_not_the_page(tmp_path):
    c = client(tmp_path)
    assert c.get("/assets/gone.js").status_code == 404
    assert c.post("/plan").status_code in (404, 405)

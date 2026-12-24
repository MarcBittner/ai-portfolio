from fastapi.testclient import TestClient

from castdesk.main import create_app


def test_serves_the_page_and_health_and_takes_no_data(tmp_path):
    (tmp_path / "index.html").write_text("<title>desk</title>")
    client = TestClient(create_app(tmp_path))
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert "desk" in page.text
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["cache-control"] == "no-cache"
    assert client.post("/", content="serial,part").status_code == 405
    assert client.get("/nothing").status_code == 404


def test_health_answers_without_a_built_page(tmp_path):
    assert TestClient(create_app(tmp_path / "missing")).get("/health").status_code == 200

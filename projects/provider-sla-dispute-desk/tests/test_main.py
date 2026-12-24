from pathlib import Path

from fastapi.testclient import TestClient

from sladesk.main import create_app


def build(tmp_path: Path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>desk</title>")
    (tmp_path / "assets" / "a.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health_answers_without_a_build(tmp_path):
    client = TestClient(create_app(tmp_path / "missing"))
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 404


def test_page_forbids_sending_data_elsewhere(tmp_path):
    response = build(tmp_path).get("/")
    assert "<title>desk</title>" in response.text
    assert "connect-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "no-cache"


def test_the_server_takes_no_ticket_data(tmp_path):
    client = build(tmp_path)
    assert client.post("/", content="number,at").status_code == 405
    assert client.get("/../pyproject.toml").status_code == 404
    assert client.get("/health").status_code == 200

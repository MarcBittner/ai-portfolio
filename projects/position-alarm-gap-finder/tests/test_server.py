from fastapi.testclient import TestClient

from gapfinder.main import app


def test_health_and_missing_files():
    http = TestClient(app)
    assert http.get("/health").json() == {"status": "ok"}
    assert "page" in http.get("/").text
    assert http.get("/nothing").status_code == 404

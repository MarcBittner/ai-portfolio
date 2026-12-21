import pytest
from fastapi.testclient import TestClient

from desk.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "SRE desk" in c.get("/").text


@pytest.mark.parametrize("path", ["/api/plan/risky-replace", "/api/rca/flow-change-drop", "/api/dr/slow"])
def test_endpoints(path):
    assert c.get(path).status_code == 200


def test_unknown_is_404():
    assert c.get("/api/plan/nope").status_code == 404

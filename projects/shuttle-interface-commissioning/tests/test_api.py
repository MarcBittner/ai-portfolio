import os

import pytest
from fastapi.testclient import TestClient

from interface_desk.app import app

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL in DATABASE_URL")


def test_commissioning_reaches_go_live():
    with TestClient(app) as client:
        client.post("/api/reset")
        state = client.post("/api/tests/run").json()
        assert state["go_live"]["open_tests"] == ["SAT-01", "SAT-02", "SAT-03", "UAT-01", "UAT-02"]
        for change in ("CR-101", "CR-102", "CR-103", "CR-104"):
            state = client.post(f"/api/changes/{change}/apply").json()
        assert not state["go_live"]["ready"]
        assert {t["status"] for t in state["tests"]} == {"re-test"}
        assert client.post("/api/tests/run").json()["go_live"]["ready"]
        assert client.post("/api/changes/CR-999/apply").status_code == 404


def test_health_and_document():
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert "shuttle.move" in client.get("/api/interface-document").text

import pytest
from fastapi.testclient import TestClient

from alarmcases.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Try this setting on the week" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_one_visitor_does_not_change_what_the_next_one_sees():
    start = client.post("/api/run", json={}).json()
    changed = client.post("/api/run", json={"rule": "powershell", "points": 5, "line": 75}).json()
    assert changed["cases_total"] < start["cases_total"]
    assert client.post("/api/run", json={}).json() == start


@pytest.mark.parametrize("body", [
    {"rule": "password_memory", "points": 5},
    {"points": -1},
    {"points": 41},
    {"points": "5"},
    {"line": 0},
    {"line": 1000},
    {"query": "index=*"},
])
def test_settings_outside_the_allowed_range_are_refused(body):
    assert client.post("/api/run", json=body).status_code == 422

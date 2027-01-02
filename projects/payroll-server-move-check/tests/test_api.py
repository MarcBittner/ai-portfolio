import pytest
from fastapi.testclient import TestClient

from paymove.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as client:
        yield client


def test_health_and_the_first_screen(client):
    assert client.get("/health").status_code == 200
    page = client.get("/").text
    assert "Can payroll move to the new servers tonight?" in page and "Check the new servers" in page
    assert "PeopleSoft and Oracle Database do not run here" in page


def test_start_has_three_choices_and_the_count(client):
    start = client.get("/api/start").json()
    assert [c["value"] for c in start["choices"]] == ["A", "B", "C"]
    assert start["count"]["faults"] == 30 and start["count"]["clean"] == 10


@pytest.mark.parametrize("choice,verdict", [("A", "NO-GO"), ("B", "GO WITH ONE OPEN POINT"), ("C", "GO")])
def test_a_press(client, choice, verdict):
    body = client.post("/api/check", json={"choice": choice}).json()
    assert body["headline"] == verdict


@pytest.mark.parametrize("body", [{"choice": "http://evil.example"}, {"choice": "D"}, {}, {"choice": "A" * 5000}])
def test_nothing_typed_is_taken(client, body):
    assert client.post("/api/check", json=body).status_code == 422

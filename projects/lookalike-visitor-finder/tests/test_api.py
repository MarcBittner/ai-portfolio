import pytest
from fastapi.testclient import TestClient

from lookfinder import engine
from lookfinder.app import create_app


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app())


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "Find the ten most alike" in client.get("/").text


@pytest.mark.parametrize("amount", ["3", "10", "all"])
def test_every_prepared_visitor_gets_two_lists_of_ten(client, amount):
    for number in range(1, engine.PREPARED_PLANS + 1):
        data = client.post("/api/find", json={"visitor": number, "known": amount}).json()
        for method in engine.METHODS:
            found = data["lists"][method]
            assert len(found["visitors"]) == 10
            assert found["found"] == sum(v["same"] for v in found["visitors"])
        assert data["did"]


def test_one_visitors_change_does_not_reach_another(client):
    first = client.post("/api/find", json={"visitor": 1, "known": "3"}).json()
    client.post("/api/find", json={"visitor": 2, "known": "all"})
    assert client.post("/api/find", json={"visitor": 1, "known": "3"}).json() == first


@pytest.mark.parametrize("method", engine.METHODS)
def test_why(client, method):
    data = client.post("/api/why", json={"visitor": 1, "known": "all", "method": method, "neighbour": 5}).json()
    assert len(data["pages"]) <= 3


@pytest.mark.parametrize("body", [{"visitor": 9, "known": "3"}, {"visitor": 1, "known": "4"}, {"visitor": "x"}])
def test_what_is_not_offered_is_refused(client, body):
    assert client.post("/api/find", json=body).status_code == 422

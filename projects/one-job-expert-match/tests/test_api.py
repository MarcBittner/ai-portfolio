"""The routes a visitor can reach, and that one visitor's choice stays theirs."""
from fastapi.testclient import TestClient

from onejob.app import app

client = TestClient(app)


def test_health():
    assert client.get("/health").status_code == 200


def test_the_choice_comes_with_the_request_and_nothing_is_kept():
    first = client.get("/api/run").json()
    other = client.get("/api/run?amendment=1").json()
    assert other["headline"] != first["headline"]
    assert client.get("/api/run").json() == first


def test_bad_input_is_refused():
    assert client.get("/api/run?amendment=7").status_code == 422
    assert client.get("/api/invite?requirement=1&person=" + "x" * 50).status_code == 422
    assert client.get("/api/invite?requirement=1&person=p37").status_code == 409


def test_the_count():
    data = client.get("/api/count").json()
    assert data["requirements"] == 20

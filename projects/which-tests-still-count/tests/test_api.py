import pytest
from fastapi.testclient import TestClient

from stillcounts import app, count


@pytest.fixture
def client(built):
    return TestClient(app.create_app(built))


def test_health_and_first_page(client):
    assert client.get("/health").status_code == 200
    page = client.get("/").text
    assert "Can this device software go out, or is proof missing?" in page
    assert "This is not a medical product and no advice on one." in page


def test_the_check_decides_and_the_page_numbers_equal_a_fresh_run(client, built):
    today = client.post("/api/check", json={"step": "today"}).json()
    assert today["answer"] == "No. 2 of 16 are not proven."
    assert client.get("/api/count").json() == count.count(built)


def test_only_the_four_prepared_steps_are_accepted(client):
    for body in ({"step": "x"}, {"step": "../data"}, {}, {"step": "today" * 100}):
        assert client.post("/api/check", json=body).status_code == 422


def test_no_internal_id_of_a_function_key_reaches_the_page(client):
    text = client.post("/api/check", json={"step": "number"}).text
    assert "null" not in text and ".c:" not in text

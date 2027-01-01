import pytest
from fastapi.testclient import TestClient

from gaugetrace.app import create_app


@pytest.fixture(scope="module")
def client(built):
    return TestClient(create_app(built[0]))


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "Find the orders" in client.get("/").text
    assert client.get("/web/app.js").status_code == 200


def test_from_the_sentence_to_the_calibration_paper(client):
    run = client.get("/api/run").json()
    assert "need a second test" in run["sentence"]
    assert [line["choice"] for line in run["compare"]] == ["last_good", "earliest", "likely"]
    order = run["orders"][0]["order_no"]
    serial = client.get("/api/order", params={"order_no": order}).json()["serials"][0]
    way = client.get("/api/way", params=serial | {"choice": "last_good"}).json()
    assert way["order"]["order_no"] == order
    assert way["paper"]["certificate"] == "CAL-2026-1229"
    assert way["gauge"]["name"] == "RG-03"
    assert len(way["reading"]["points"]) == 2


def test_another_day_moves_the_list_and_keeps_visitors_apart(client):
    first = client.get("/api/run").json()
    later = client.get("/api/run", params={"choice": "likely"}).json()
    assert len(later["orders"]) < len(first["orders"])
    assert client.get("/api/run").json()["sentence"] == first["sentence"]


@pytest.mark.parametrize("url", [
    "/api/run?choice=tomorrow",
    "/api/order?order_no=SO-1%27%20or%201=1",
    "/api/way?serial=26-000001-and-much-more",
])
def test_input_outside_the_form_is_refused(client, url):
    assert client.get(url).status_code == 422


def test_an_order_not_on_the_list_says_so(client):
    got = client.get("/api/order", params={"order_no": "SO-1"})
    assert got.status_code == 404
    assert "not on the list" in got.json()["detail"]


def test_code_and_practice_are_shown(client):
    assert "gauge_log" in client.get("/api/code").json()["sql"]
    assert client.get("/api/practice").json()["shown"] == 100

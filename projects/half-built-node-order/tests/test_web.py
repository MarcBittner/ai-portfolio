import time

import pytest
from fastapi.testclient import TestClient

from nodeorder.web import create_app

ORDER = {"network": "amber", "size": "small", "fault": "answer", "key": False}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    app = create_app(tmp_path_factory.mktemp("web"), speed=0.1, ack_wait=1.5)
    with TestClient(app) as client:
        yield client


def wait(client, order_id):
    for _ in range(300):
        view = client.get(f"/api/orders/{order_id}").json()
        if view["status"] != "running":
            return view
        time.sleep(0.1)
    raise AssertionError("the order never finished")


def test_page_and_health(client):
    assert client.get("/health").status_code == 200
    assert "Place the order" in client.get("/").text


def test_an_order_over_http(client):
    order_id = client.post("/api/orders", json=ORDER).json()["id"]
    view = wait(client, order_id)
    assert view["node_count"] == 2
    assert view["customer"][-1]["text"].startswith("Your node is ready")
    assert client.delete(f"/api/orders/{order_id}").status_code == 204
    assert client.get(f"/api/orders/{order_id}").status_code == 404


@pytest.mark.parametrize("field, value", [("network", "x" * 500), ("size", "huge"), ("fault", "rm -rf /")])
def test_only_listed_choices_are_accepted(client, field, value):
    assert client.post("/api/orders", json=ORDER | {field: value}).status_code == 422


def test_a_visitor_cannot_kill_a_worker(client):
    assert client.post("/api/orders", json=ORDER | {"die": "start:after"}).status_code == 422


def test_recorded_results_are_complete(client):
    data = client.get("/api/recorded").json()
    assert data["orders"] == 200
    assert data["with_key"]["twice"] == 0
    assert data["without_key"]["twice"] > 0

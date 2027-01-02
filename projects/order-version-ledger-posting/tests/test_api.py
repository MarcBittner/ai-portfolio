import json

from fastapi.testclient import TestClient

from orderpost import db, night
from orderpost.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    page = client.get("/").text
    assert "The company, orders and amounts are made up." in page and "Post the messages" in page


def test_the_count_on_the_page_is_the_result_file():
    assert client.get("/api/count").json() == json.loads((db.DATA / "count_result.json").read_text())


def test_run_and_a_second_visitor_starts_from_the_same_twelve():
    first = client.post("/api/run", json={"rule": "24"}).json()
    second = client.post("/api/run", json={"rule": "none"}).json()
    assert first["tie_sentence"].endswith("Check the rule.")
    assert second["rule"] is None
    assert second["counts"]["rule"] == 2


def test_any_other_rule_is_refused():
    assert client.post("/api/run", json={"rule": "13"}).status_code == 422


def test_one_file_gets_its_verdict():
    body = night.deliveries()[0]["body"]
    assert client.post("/api/messages", content=body).json()["state"] == "repeat"
    assert client.post("/api/messages", content=b"<x").json()["reason"] == "broken"
    assert client.post("/api/messages", content=b"x" * 200_001).status_code == 413
    assert client.post("/api/messages", content=body, headers={"x-location": "SOUTH", "x-message-id": "Z"}).json()[
        "reason"] == "header_mismatch"

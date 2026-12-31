import pytest
from fastapi.testclient import TestClient

from stalled.api import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with TestClient(app) as c:
        yield c


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "Prepare the requests" in client.get("/").text


def test_board_answers_the_question(client):
    b = client.get("/api/board").json()
    assert b["most_money"]["step"] == 1 and b["most_people"]["step"] == 0
    assert b["reason"]["code"] == "signature"
    assert b["reader"] == "recorded"
    assert b["measure"] == {**b["measure"], "right": 60, "wrong": 0, "word_rule_right": 45, "of": 60}
    assert len(b["saveable"]) == b["most_money"]["people"] - sum(r["count"] for r in b["reasons"] if not r["doctor"])


def test_requests_name_exactly_the_missing_item(client):
    requests = client.post("/api/requests").json()["requests"]
    sig = next(r for r in requests if r["reason"] == "signature")
    assert "signature" in sig["text"] and "quantity" not in sig["text"] and "date" not in sig["text"]
    none = next(r for r in requests if r["reason"] == "no_order")
    for part in ("Medicare", "order date", "description", "quantity", "NPI", "signature"):
        assert part in none["text"]


def test_run_and_the_same_lot_gives_the_same_result(client):
    approved = [r["order"] for r in client.post("/api/requests").json()["requests"]]
    first = client.post("/api/run", json={"approved": approved, "seed": 11}).json()
    assert first["effect"]["verdict"] == "helps"
    assert first["money_after"] < first["money_before"]
    assert client.post("/api/run", json={"approved": approved, "seed": 11}).json() == first
    assert client.post("/api/run", json={"approved": approved}).status_code == 200


def test_bad_runs_are_refused_with_a_reason(client):
    for body in ({"approved": []}, {"approved": ["R-99999"]}, {"approved": ["x" * 50]}, {"approved": ["R-1"] * 601}, {}):
        r = client.post("/api/run", json=body)
        assert r.status_code == 422, body
    assert client.post("/api/run", content=b"x" * 30000).status_code == 413


def test_the_page_shows_medicares_list_word_for_word(client):
    page = client.get("/").text
    for element in (
        "Beneficiary's name or Medicare Beneficiary Identifier (MBI)",
        "Order Date",
        "General description of the item",
        "Quantity to be dispensed, if applicable",
        "Treating Practitioner Name or NPI",
        "Treating practitioner's signature",
    ):
        assert f"<li>{element}</li>" in page

from fastapi.testclient import TestClient

from raggate import core
from raggate.api import app

client = TestClient(app)
SAMPLE = client.get("/api/sample").json()


def compare(candidate, **extra):
    body = {k: SAMPLE[k] for k in ("documents", "questions", "live", "minimum")}
    return client.post("/api/compare", json={**body, "candidate": candidate, **extra})


def test_cost_cut_is_held_and_names_what_broke():
    r = compare(SAMPLE["candidate"]).json()
    assert r["gate"]["ship"] is False
    assert r["candidate"]["metrics"]["tokens"] < r["live"]["metrics"]["tokens"]
    assert r["candidate"]["metrics"]["retrieval"] < r["live"]["metrics"]["retrieval"]
    assert r["gate"]["broke"]


def test_better_setup_ships_and_breaks_nothing():
    gate = compare(SAMPLE["fix"]).json()["gate"]
    assert gate["ship"] is True and gate["broke"] == []


def test_a_question_that_stops_working_holds_the_release():
    row = {"question": "q", "passed": True}
    live = {"rows": [row], "metrics": {}}
    new = {"rows": [{**row, "passed": False}], "metrics": {"retrieval": 100, "answers": 100, "refusals": 100}}
    result = core.gate(live, new, {"retrieval": 0, "answers": 0, "refusals": 0})
    assert result["ship"] is False and result["broke"] == ["q"]


def test_model_sentences_are_checked_against_the_passages():
    passages = [{"doc": "Delivery", "text": "The delivery fee is 65 dollars each way."}]
    good, wrong, loose = core.grounding(
        "The delivery fee is 65 dollars each way. The delivery fee is 40 dollars each way. "
        "Drones drop parcels on balconies.",
        passages,
    )
    assert good["supported"] and not wrong["supported"] and "40" in wrong["why"] and not loose["supported"]


def test_wrong_input_names_the_field():
    r = compare(SAMPLE["candidate"], questions="no separator here")
    assert r.status_code == 422 and r.json()["error"].startswith("questions:")
    r = compare({**SAMPLE["candidate"], "top_k": 0})
    assert r.status_code == 422 and "top_k" in r.json()["error"]


def test_without_a_model_the_app_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = {"documents": SAMPLE["documents"], "question": "Delivery fee?", "config": SAMPLE["live"]}
    r = client.post("/api/ask", json=body).json()
    assert r["reply"] == "" and "No model" in r["problem"] and r["passages"]

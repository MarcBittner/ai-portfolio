import pytest
from fastapi.testclient import TestClient

from rundesk import agent, evaluate, history
from rundesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_feeds_merge_on_one_clock_and_unit():
    run = history.runs()["R2041"]
    lab = [p for p in run["points"] if p["source"] == "lab"]
    assert len(lab) == 21
    assert all(0 <= p["hour"] % 12 < 1 for p in lab)
    assert all(p["glucose"] < 10 for p in lab)


def test_unmatched_sample_is_held_back_not_used():
    run = history.runs()["R2043"]
    assert [q["row"] for q in run["quarantined"]] == ["LAB-2043-99"]
    assert all(p["row"] != "LAB-2043-99" for p in run["points"])


@pytest.mark.parametrize("rid,expected", [
    ("R2041", [("do", "low", "agitation_drop")]),
    ("R2042", [("temp", "high", "jacket_control_fault")]),
    ("R2043", [("glucose", "low", "feed_not_delivered")]),
    ("R2044", [("ph", "flat", "probe_fault")]),
    ("R2045", []),
])
def test_live_runs(rid, expected):
    assert [(a["signal"], a["kind"], a["cause"]) for a in history.runs()[rid]["alerts"]] == expected


def test_evidence_rows_exist_in_the_run():
    for run in history.runs().values():
        rows = {p["row"] for p in run["points"]}
        for a in run["alerts"]:
            assert {e["row"] for e in a["evidence"]} <= rows


def test_eval_gate_passes():
    assert evaluate.run()["gate"] == "pass"


def test_unsupported_model_answer_is_replaced(monkeypatch):
    a = history.runs()["R2041"]["alerts"][0]
    monkeypatch.setattr(agent.llm, "ask", lambda *x: {"tier": "fallback", "label": "m", "data": {
        "cause": "agitation_drop", "explanation": "Oxygen hit 2.5.", "rows": ["BR-2041-999"]}})
    out = agent.explain(a, "v")
    assert out["source"] == "rules"
    assert len(out["rejected"]) == 2


def test_history_question_and_refusal():
    found = client.post("/api/ask", json={"question": "Which runs lost dissolved oxygen?"}).json()
    assert {m["run"] for m in found["matches"]} == {"R2007", "R2041"}
    assert client.post("/api/ask", json={"question": "What was the final antibody titer?"}).json()["filter"] is None


def test_record_needs_a_person_and_opens_once():
    aid = history.runs()["R2042"]["alerts"][0]["id"]
    headers = {"x-session": "t"}
    assert client.post("/api/records", json={"alert": aid, "approver": "  "}, headers=headers).status_code == 422
    assert client.post("/api/records", json={"alert": aid, "approver": "qa"}, headers=headers).json()["number"] == "DEV-001"
    assert client.post("/api/records", json={"alert": aid, "approver": "qa"}, headers=headers).status_code == 409


def test_pages():
    assert client.get("/health").json()["status"] == "ok"
    assert "Bioreactor run deviation desk" in client.get("/").text

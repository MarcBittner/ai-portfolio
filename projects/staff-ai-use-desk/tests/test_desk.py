from fastapi.testclient import TestClient

from usedesk import engine, llm
from usedesk.api import app

client = TestClient(app)


def h(name):
    return {"x-sandbox": name}


def sign_all(sid, rid, risk="low"):
    for k in engine.CHECK_KEYS:
        assert client.post(f"/api/requests/{rid}/review", json={"check": k, "risk": risk, "reviewer": "Test Reviewer"}, headers=h(sid)).status_code == 200


def test_restricted_place_stops_and_nothing_is_sent(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sent")))
    d = client.post("/api/requests/field-reports/try", json={"text": "Lantern Fellowship in Vashal, write to a@b.org"}, headers=h("s1")).json()
    assert d["screen"]["verdict"] == "stop" and d["answer"] is None


def test_model_gets_only_the_redacted_copy(monkeypatch):
    seen = {}
    monkeypatch.setattr(llm, "chat", lambda system, prompt, **k: seen.update(prompt=prompt) or {"text": "ok", "label": "m", "model": "m", "tier": "t"})
    client.post("/api/requests/donor-thanks/try", json={"text": "Thank Mrs. Ruth Calder (ruth@example.com, +44 7700 900123) for $2,500."}, headers=h("s2"))
    assert seen["prompt"] == "Thank [PERSON 1] ([EMAIL 1], [PHONE 1]) for [AMOUNT 1]."


def test_no_model_says_so():
    d = client.post("/api/requests/policy-answers/try", json={"text": "How much leave carries over?"}, headers=h("s3")).json()
    assert d["answer"] is None and "No model" in d["by"]


def test_pilot_needs_all_checks_and_none_high():
    week = {"users": 6, "uses": 40, "minutes_saved": 30, "checked": 20, "needed_fix": 1, "confidence": 4}
    url = "/api/requests/field-reports"
    assert client.post(f"{url}/week", json=week, headers=h("s4")).status_code == 409
    sign_all("s4", "field-reports", "high")
    assert client.post(f"{url}/week", json=week, headers=h("s4")).status_code == 409
    sign_all("s4", "field-reports")
    assert client.post(f"{url}/week", json=week, headers=h("s4")).json()["decision"]["call"] == "Continue"
    assert client.post(f"{url}/adopt", json={}, headers=h("s4")).json()["stage"] == "Everyday use"


def test_seeded_calls_and_sandboxes_are_separate():
    rows = {r["id"]: r for r in client.get("/api/board", headers=h("s5")).json()["requests"]}
    assert rows["donor-thanks"]["decision"]["call"] == "Continue"
    assert rows["invoice-coding"]["decision"]["call"] == "Stop"
    sign_all("s5", "policy-answers")
    other = {r["id"]: r for r in client.get("/api/board", headers=h("s6")).json()["requests"]}
    assert other["policy-answers"]["stage"] == "Review"


def test_bad_week_and_new_request():
    bad = {"users": 5, "uses": 10, "minutes_saved": 1, "checked": 2, "needed_fix": 3, "confidence": 3}
    assert client.post("/api/requests/donor-thanks/week", json=bad, headers=h("s7")).status_code == 422
    new = {"team": "Publishing", "title": "Format study notes", "task": "Tidy layouts.", "people": 4, "runs": 10, "minutes": 20}
    assert client.post("/api/requests", json=new, headers=h("s7")).json()["stage"] == "Review"


def test_report_totals_and_next_steps():
    d = client.get("/api/report", headers=h("s8")).json()
    assert d["totals"]["everyday"] == 1 and d["totals"]["waiting_review"] == 3
    assert {r["next"] for r in d["rows"] if r["call"] == "Stop"} == {"End the pilot and write down why."}

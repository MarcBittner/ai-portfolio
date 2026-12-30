from fastapi.testclient import TestClient

from discovery_desk.api import app
from discovery_desk.data import CHECKS, NOTES

client = TestClient(app)


def discover(notes=NOTES):
    return client.post("/api/discover", json={"notes": notes}).json()


def review(**over):
    body = {"notes": NOTES, "case": "underwriting", "done": list(CHECKS), "time_cut": 58,
            "errors_hand": 3, "errors_tool": 2, "use": 80, **over}
    return client.post("/api/review", json=body).json()


def test_notes_become_testable_problems_and_a_ranking():
    out = discover()
    assert [s["testable"] for s in out["statements"]] == [True, True, True, False]
    assert len(out["statements"][3]["ask"]) == 2
    assert [(r["key"], r["hours"]) for r in out["roadmap"]] == [("underwriting", 126), ("loan_docs", 40), ("pipeline", 25.8)]
    assert [r["verdict"] for r in out["roadmap"]] == ["build first", "next", "fix the data first"]


def test_answering_the_question_puts_the_task_on_the_roadmap():
    notes = [*NOTES[:3], {"who": "Asset manager", "text": "Quarterly reports: 12 hours per report, 9 reports a quarter."}]
    assert {r["key"]: r["hours"] for r in discover(notes)["roadmap"]}["reporting"] == 36


def test_go_live_is_refused_while_a_check_is_open():
    out = review(done=["owner"])
    assert out["decision"] == "Do not go live yet" and len(out["blockers"]) == len(CHECKS) - 1


def test_decision_follows_the_measures():
    assert review()["decision"] == "Expand"
    assert "Loan covenant abstraction" in review()["readout"]
    out = review(errors_tool=5, use=60)
    assert out["decision"] == "Stay on this use case" and len(out["missed"]) == 2


def test_brief_and_wrong_input():
    assert client.post("/api/brief/underwriting", json={"notes": NOTES}).json()["metrics"]
    r = client.post("/api/brief/reporting", json={"notes": NOTES})
    assert r.status_code == 422 and r.json()["detail"].startswith("case:")
    assert client.post("/api/discover", json={"notes": [{"who": "x", "text": "y" * 601}]}).status_code == 422
    assert client.get("/").status_code == 200

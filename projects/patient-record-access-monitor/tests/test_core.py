from fastapi.testclient import TestClient

from pram import evaluate, explain, monitor
from pram.api import app

client = TestClient(app)


def test_catches_every_planted_incident_and_no_benign_one():
    r = evaluate.evaluate()
    assert r["passed"]
    assert r["monitor"] == {"caught": 5, "false_cases": 0, "benign_flagged": 0}


def test_cases_are_ranked_and_carry_evidence():
    cases = monitor.alerts()
    assert [c["score"] for c in cases] == sorted((c["score"] for c in cases), reverse=True)
    assert all(c["signals"] and c["events"] for c in cases)


def test_night_work_with_a_care_reason_is_cleared():
    names = {c["who"] for c in monitor.cleared()}
    assert {"Sam Whitlock", "Ren Calloway", "Lia Sorensen"} <= names


def test_controls_block_without_touching_legitimate_reads():
    none = monitor.replay(set())
    full = monitor.replay(set(monitor.CONTROLS))
    assert none["blocked"] == 0
    assert full["blocked"] > 0 and full["legit_blocked"] == 0
    assert all(c["blocked"] for c in full["cases"])


def test_bulk_limit_allows_exactly_the_quota():
    case = next(c for c in monitor.replay({"bulk"})["cases"] if "bulk-exported" in c["title"])
    assert case["events"] - case["blocked"] == monitor.BULK_CHARTS


def test_model_text_is_checked():
    a = monitor.alerts()[0]
    assert explain.verify(f"{a['staff_name']} exported many charts at once, which billing does not need.", a)[0]
    assert not explain.verify(f"{a['staff_name']} exported 900 charts.", a)[0]
    assert not explain.verify(f"{a['staff_name']} was snooping.", a)[0]
    assert not explain.verify(f"{a['staff_name']} did this and it is legitimate.", a)[0]
    assert not explain.verify("Someone exported charts.", a)[0]


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/alerts").json()["cases"]) == 5
    assert client.post("/api/replay", json={"controls": ["relationship"]}).json()["legit_blocked"] == 0
    assert client.post("/api/replay", json={"controls": ["nope"]}).status_code == 422
    assert client.post("/api/explain/A99").status_code == 404
    assert client.get("/").status_code == 200

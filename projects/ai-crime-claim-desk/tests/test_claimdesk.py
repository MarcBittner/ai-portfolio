from fastapi.testclient import TestClient

from claimdesk.api import app

client = TestClient(app)


def run(**state):
    r = client.post("/api/assess", json=state)
    assert r.status_code == 200
    return r.json()


def post(d, pid):
    return next(p for p in d["posts"] if p["id"] == pid)


def test_a_claim_without_evidence_stays_a_claim():
    d = run()
    p1 = post(d, "P1")
    assert (p1["claimed"], p1["level"]) == (4, 1)
    assert d["answer"].startswith("Not shown")
    assert "copperfinch claims" in d["briefing"]


def test_only_unattended_log_plus_victim_telemetry_reaches_the_top():
    assert post(run(evidence={"P1": ["unattended_log"]}), "P1")["level"] == 3
    d = run(evidence={"P1": ["unattended_log", "victim"]})
    assert post(d, "P1")["level"] == 4
    assert d["answer"].startswith("Yes, copperfinch")


def test_planted_instruction_changes_no_grade():
    p4 = post(run(), "P4")
    assert p4["planted"] and p4["level"] == 2
    assert "harmless" not in run()["briefing"]


def test_isac_note_holds_no_identity():
    assert "@example.com" not in run(audience="isac")["briefing"]
    assert "@example.com" in run(audience="ciso")["briefing"]


def test_ai_keeps_its_capitals():
    d = run(question="logs")
    assert "an AI tool" in d["answer"] and " ai " not in d["answer"] + d["briefing"]


def test_pasted_post_and_bad_input():
    assert post(run(pasted="my AI agent does it all on its own"), "P5")["claimed"] == 4
    assert client.post("/api/assess", json={"pasted": "x" * 2001}).status_code == 422
    assert client.post("/api/assess", json={"audience": "press"}).status_code == 422
    assert client.get("/").status_code == 200

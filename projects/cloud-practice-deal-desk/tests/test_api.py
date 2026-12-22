from fastapi.testclient import TestClient

from dealdesk import ai
from dealdesk.api import app

client = TestClient(app)
NORTHWIND = "/api/opportunities/northwind"


def assign(path, skill, name):
    return client.post(f"{path}/assign", json={"skill": skill, "name": name})


TEAM = [("Hybrid cloud", "Priya Raman"), ("Infrastructure-as-Code", "Elena Petrova"), ("Security", "Hannah Okafor")]


def test_proposal_waits_for_review_and_staffing_then_sends():
    client.post("/api/reset")
    assert [f["id"] for f in client.get(NORTHWIND).json()["findings"]] == ["SEC-1", "SCA-1", "SEC-2"]
    assert client.post(f"{NORTHWIND}/send").status_code == 409
    assert client.post(f"{NORTHWIND}/reference").json()["findings"] == []
    assert client.post(f"{NORTHWIND}/summary").status_code == 409
    for skill, name in TEAM:
        assert assign(NORTHWIND, skill, name).status_code == 200
    summary = client.post(f"{NORTHWIND}/summary").json()["summary"]
    assert "$96,000" in summary["text"]
    assert client.post(f"{NORTHWIND}/send").json()["stage"] == "Proposal sent"
    booked = {t["name"]: t["booked"] for t in client.get("/api/board").json()["team"]}
    assert booked["Priya Raman"] == 36
    assert assign(NORTHWIND, "Security", "").status_code == 409


def test_over_capacity_is_refused_and_shown_as_hiring_gap():
    client.post("/api/reset")
    r = assign(NORTHWIND, "Hybrid cloud", "Tom Becker")
    assert r.status_code == 409 and "6 free hours" in r.json()["detail"]
    assert {"client": "Harbor Mutual", "skill": "VMware", "hours": 16} in client.get("/api/board").json()["gaps"]


def test_summary_check_rejects_invented_claims():
    facts = {"client": "Acme", "need": "Move.", "offering": "X", "weeks": 8, "price": 96000, "team": ["A"]}
    good = "Acme: an 8-week engagement for $96,000."
    assert ai.summary(facts, chat=lambda *_: (good, "m"))["source"] == "m"
    bad = ai.summary(facts, chat=lambda *_: (good + " You will save 40%.", "m"))
    assert bad["source"].startswith("Practice template") and "promised" in bad["checked"]
    assert "left out" in ai.summary(facts, chat=lambda *_: ("Hello", "m"))["checked"]

from fastapi.testclient import TestClient

from office import engine
from office.api import app
from office.data import PILOTS

c = TestClient(app)


def test_gate_verdicts():
    by = {p["id"]: engine.gate_result(p)["verdict"] for p in PILOTS}
    assert by["P1"] == "Cleared" and by["P2"] == "Conditional" and by["P5"] == "Needs data"


def test_pilot_progress_and_next_step():
    d = {p["id"]: engine.stage_decision(p) for p in PILOTS}
    assert d["P1"]["progress"] == 0.7 and d["P1"]["next"] == "Keep piloting"
    assert d["P2"]["next"] == "Move to production"
    assert d["P6"]["next"] == "Stop or redesign"
    assert d["P4"]["next"] == "Scale"


def test_roadmap_respects_budget_and_blocks_missing_data():
    r = engine.build_roadmap()
    assert r["spent_k"] <= r["budget_k"]
    assert "P3" not in [x["id"] for x in r["plan"]]
    assert any(x["id"] == "P3" and "Blocked" in x["why"] for x in r["deferred"])
    small = engine.build_roadmap(budget_k=100)
    assert any(x["why"] == "Over the budget" for x in small["deferred"])


def test_what_if_unblocks_pilot():
    r = engine.what_if("P3", ["data_classified", "pii_reviewed"])
    assert "P3" in [x["id"] for x in r["plan"]]


def test_api():
    assert c.get("/health").status_code == 200
    assert c.get("/api/board").json()["metrics"]["pilots"] == 7
    assert c.post("/api/what-if", json={"pilot_id": "P9", "gates": []}).status_code == 404
    assert c.post("/api/what-if", json={"pilot_id": "P3", "gates": ["x"]}).status_code == 422
    assert "roadmap office" in c.get("/").text


def test_consolidation_keeps_most_effective_tool():
    g = {x["category"]: x for x in engine.consolidate()["groups"]}
    drafting = {t["name"]: t["action"] for t in g["Drafting assistant"]["tools"]}
    assert drafting["Reply assistant A"] == "Keep as the shared tool"
    assert drafting["Reply assistant C"].startswith("Retire")
    assert drafting["Reply assistant B"].startswith("Move seats")
    assert g["Document automation"]["tools"][0]["action"] == "Keep"
    assert engine.consolidate()["gross_saving_k"] == 48 + 29 + 22


def test_governance_requires_security_and_privacy_for_student_data():
    g = {x["id"]: x for x in engine.governance()}
    assert g["P3"]["tier"] == "High" and "Security" in g["P3"]["approvers"]
    assert g["P4"]["approvers"] == ["Department owner"]

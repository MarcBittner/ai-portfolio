from fastapi.testclient import TestClient

from cutover import agent, ontology, parity, pipeline
from cutover.api import app


def test_pipeline_quarantines_the_bad_rows():
    db = pipeline.build()
    reasons = sorted(q["reason"] for q in pipeline.report(db)["quarantine"])
    assert reasons == ["date is not a date", "holder is not on the roster", "serial listed twice"]


def test_lineage_traces_a_reformatted_date_to_its_source_cell():
    t = pipeline.lineage(pipeline.build(), "SN-4112", "last_inventory")
    assert t["row"] == 14 and t["raw"] != t["value"] and len(t["value"]) == 10


def test_gate_opens_only_when_rules_added_and_data_gaps_accepted():
    db = pipeline.build()
    first = parity.compare(db, set(), set())
    assert not first["go"] and set(first["open_rules"]) == set(parity.RULES) and first["unexplained"] == 0
    rules = set(parity.RULES)
    with_rules = parity.compare(db, rules, set())
    assert not with_rules["go"] and with_rules["open_rules"] == [] and with_rules["open_data"]
    assert parity.compare(db, rules, set(with_rules["open_data"]))["go"]


def test_actions_respect_role_and_company():
    db, audit = pipeline.build(), []
    mine = ontology.items(db, "B Company")[0]["serial"]
    for role, unit in (("Viewer", "B Company"), ("Supply sergeant", "A Company")):
        try:
            ontology.apply(db, audit, role, unit, "record_inventory", mine)
        except ontology.Refused:
            continue
        raise AssertionError("should be refused")
    ontology.apply(db, audit, "Supply sergeant", "B Company", "record_inventory", mine)
    assert len(audit) == 3 and not ontology.items(db, "B Company")[0]["overdue"]


def test_agent_drops_proposals_that_match_no_open_issue():
    issues = ontology.issues(pipeline.build(), "B Company")
    good = issues[0]

    def chat(system, prompt, visitor):
        return f"SN-0001 escalate\n{good['serial']} {good['action']}", "model"

    out = agent.plan("anything", issues, chat=chat)
    assert [p["serial"] for p in out["proposals"]] == [good["serial"]]
    assert out["proposals"][0]["fact"] == good["fact"] and out["dropped"][0]["serial"] == "SN-0001"


def test_api_walk(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert "object model" in c.get("/").text
    body = {"role": "Commander", "unit": "B Company", "request": "overdue sensitive inventories"}
    out = c.post("/api/agent", json=body).json()
    assert out["planner"].startswith("Rule-based")
    pick = {**body, "proposal": out["proposals"][0]["id"]}
    assert c.post("/api/approve", json={**pick, "role": "Viewer"}).status_code == 409
    assert c.post("/api/approve", json=pick).status_code == 200
    assert c.post("/api/approve", json=pick).status_code == 409


def test_actions_after_migration_leave_the_parallel_run_alone():
    c = TestClient(app)
    before = c.get("/api/cutover").json()["reports"]
    serial = c.get("/api/objects").json()["items"][0]["serial"]
    act = {"role": "Commander", "unit": "B Company", "action": "record_inventory", "serial": serial}
    assert c.post("/api/action", json=act).status_code == 200
    assert c.get("/api/cutover").json()["reports"] == before

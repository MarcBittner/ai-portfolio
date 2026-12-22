from fastapi.testclient import TestClient

from hcedesk import agent, design, engagement
from hcedesk.api import app
from hcedesk.audit import Audit

client = TestClient(app)


def inv(pid, sid="t"):
    return client.post("/api/investigate", json={"session": sid, "patient": pid}).json()


def test_each_patient_gets_the_cause_its_data_implies():
    got = {p: agent.investigate(p)["cause"] for p in ("P-1001", "P-1002", "P-1003", "P-1004", "P-1005", "P-1006")}
    assert got == {
        "P-1001": "authorization expired",
        "P-1002": "diagnosis missing on order",
        "P-1003": "address mismatch",
        "P-1004": "eligibility lapsed",
        "P-1005": "on track",
        "P-1006": "order unsigned",
    }


def test_trace_never_contains_raw_identifiers():
    blob = str(agent.investigate("P-1003"))
    for raw in ("P-1003", "555-0103", "M. Okafor", "221 Cedar Ln Apt 4", "221 Cedar Lane", "A. Rivera"):
        assert raw not in blob


def test_write_needs_the_named_role_and_a_name():
    inv("P-1001")
    assert (
        client.post("/api/approve", json={"session": "t", "patient": "P-1001", "role": "prescriber", "name": "Sam"}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/approve", json={"session": "t", "patient": "P-1001", "role": "prior-auth pharmacist", "name": " "}
        ).status_code
        == 422
    )
    ok = client.post("/api/approve", json={"session": "t", "patient": "P-1001", "role": "prior-auth pharmacist", "name": "Sam"})
    assert ok.status_code == 200 and ok.json()["executed"] == "claims.request_renewal"


def test_no_action_on_a_case_that_needs_none():
    inv("P-1005", "u")
    assert client.post("/api/approve", json={"session": "u", "patient": "P-1005", "role": "x", "name": "y"}).status_code == 409


def test_audit_chain_detects_tampering():
    a = Audit()
    a.add("a", "1")
    a.add("b", "2")
    assert a.valid()
    a.rows[0]["detail"] = "changed"
    assert not a.valid()


def test_go_live_blocks_until_safety_checks_pass():
    assert engagement.readiness([])["verdict"] == "NOT READY"
    assert engagement.readiness(["phi", "minimum", "writes", "audit"])["verdict"] == "READY WITH OPEN ITEMS"
    assert engagement.readiness([c[0] for c in engagement.CHECKS])["verdict"] == "READY"


def test_readout_counts_only_this_sessions_cases():
    for p in ("P-1001", "P-1005", "P-1003"):
        inv(p, "r")
    r = client.get("/api/readout", params={"session_id": "r"}).json()
    assert (r["investigated"], r["stuck"]) == (3, 2)
    assert r["minutes_saved_estimate"] == 60
    assert client.get("/api/readout", params={"session_id": "empty"}).json()["investigated"] == 0


def test_health_and_unknown_patient():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/api/investigate", json={"session": "t", "patient": "P-9"}).status_code == 404


def test_design_review_gate_accepts_only_safe_choices():
    assert design.evaluate_design({})["verdict"] == "IN REVIEW"
    assert len(design.evaluate_design({})["open"]) == len(design.DECISIONS)
    ok = design.evaluate_design(dict(design.RECOMMENDED))
    assert ok["verdict"] == "DESIGN READY" and ok["failed"] == []
    unsafe = dict(design.RECOMMENDED) | {"write_path": "agent_direct"}
    bad = design.evaluate_design(unsafe)
    assert bad["verdict"] == "CHANGES REQUIRED"
    assert [f["id"] for f in bad["failed"]] == ["write_path"]
    # both model_role options are safe; the gate is the control, not one taste
    assert design.evaluate_design(dict(design.RECOMMENDED) | {"model_role": "rules_only"})["verdict"] == "DESIGN READY"


def test_design_api_rejects_unknown_choices_and_scopes_sessions():
    assert client.post("/api/design/decide", json={"session": "d1", "decision": "nope", "option": "x"}).status_code == 422
    assert (
        client.post("/api/design/decide", json={"session": "d1", "decision": "write_path", "option": "nope"}).status_code == 422
    )
    ok = client.post("/api/design/decide", json={"session": "d1", "decision": "write_path", "option": "named_approval"})
    assert ok.status_code == 200 and ok.json()["design"]["chosen_count"] == 1
    d1 = client.get("/api/design", params={"session_id": "d1"}).json()["design"]
    d2 = client.get("/api/design", params={"session_id": "d2"}).json()["design"]
    assert d1["chosen_count"] == 1 and d2["chosen_count"] == 0


def test_architecture_shows_four_systems_and_controls():
    a = design.architecture()
    ids = {n["id"] for n in a["nodes"]}
    assert {"ehr", "claims", "pharmacy", "crm", "boundary", "agent", "approver", "audit", "readout"} <= ids
    pairs = {(e["from"], e["to"]) for e in a["edges"]}
    assert ("agent", "approver") in pairs and ("approver", "audit") in pairs
    assert all(e["label"] for e in a["edges"])


def test_contract_checks_catch_missing_fields_and_leaks():
    res = design.contract_checks()
    assert res["all_passed"] and res["passed"] == res["total"] == 4
    assert all(c["deidentified"] and not c["fields_missing"] for c in res["checks"])
    assert design.field_gaps({"drug": "adalimumab"}, ["drug", "signed"]) == ["signed"]
    assert design.leaks("note for P-1005 and 555-0105", ["P-1005", "555-0105", "P-1001"]) == ["555-0105", "P-1005"]


def test_progress_gates_follow_the_engagement_order():
    ready_design = design.evaluate_design(dict(design.RECOMMENDED))
    states = {
        "investigated": 0,
        "approved": 0,
        "inventory_confirmed": False,
        "design": design.evaluate_design({}),
        "integration": None,
        "golive": engagement.readiness([]),
        "briefs_generated": 0,
        "cases_total": 6,
    }
    assert engagement.progress(states)["current"] == "discovery"
    states |= {"investigated": 1}
    assert engagement.progress(states)["current"] == "requirements"
    states |= {"inventory_confirmed": True, "design": ready_design}
    assert engagement.progress(states)["current"] == "integration"
    states |= {"integration": {"all_passed": True, "passed": 4, "total": 4}}
    assert engagement.progress(states)["current"] == "golive"
    states |= {"golive": engagement.readiness(["phi", "minimum", "writes", "audit"])}
    assert engagement.progress(states)["current"] == "postlaunch"
    states |= {"briefs_generated": 1}
    done = engagement.progress(states)
    assert done["current"] is None and done["completed"] == 6 and done["next_gate"] is None


def test_session_brief_is_grounded_and_deidentified():
    inv("P-1001", "b")
    open_brief = client.post("/api/session_brief", json={"session": "b", "audience": "executive"}).json()
    headings = [s["heading"] for s in open_brief["sections"]]
    assert {"Where the engagement stands", "What the working session showed", "Decisions needed", "Risks and open items"} <= set(
        headings
    )
    blob = str(open_brief)
    for raw in ("P-1001", "A. Rivera", "555-0101", "14 Alder St"):
        assert raw not in blob
    flat = " ".join(line for s in open_brief["sections"] for line in s["lines"])
    assert "Open —" in flat and "Go-live checklist not started" in flat
    for d in design.RECOMMENDED:
        client.post("/api/design/decide", json={"session": "b", "decision": d, "option": design.RECOMMENDED[d]})
    sec_brief = client.post("/api/session_brief", json={"session": "b", "audience": "security"}).json()
    sec_flat = " ".join(line for s in sec_brief["sections"] for line in s["lines"])
    assert "Confirmed —" in sec_flat and "PHI masking" in sec_flat
    assert client.post("/api/session_brief", json={"session": "b", "audience": "nobody"}).status_code == 422


def test_full_session_gate_flow_via_api():
    sid = "flow"
    assert client.get("/api/overview").json()["client"]
    inv("P-1001", sid)
    approved = client.post(
        "/api/approve", json={"session": sid, "patient": "P-1001", "role": "prior-auth pharmacist", "name": "Sam"}
    )
    assert approved.status_code == 200
    assert client.post("/api/inventory/confirm", json={"session": sid}).status_code == 200
    for d, o in design.RECOMMENDED.items():
        assert client.post("/api/design/decide", json={"session": sid, "decision": d, "option": o}).status_code == 200
    integ = client.post("/api/integration/run", json={"session": sid}).json()
    assert integ["all_passed"]
    ids = [c[0] for c in engagement.CHECKS]
    ready = client.post("/api/golive", json={"session": sid, "done": ids}).json()
    assert ready["verdict"] == "READY"
    brief = client.post("/api/session_brief", json={"session": sid, "audience": "executive"}).json()
    assert brief["title"] == "Executive steering brief"
    prog = client.get("/api/engagement", params={"session_id": sid}).json()
    assert prog["completed"] == 6 and prog["current"] is None
    audit = client.get("/api/audit", params={"session_id": sid}).json()
    assert audit["valid"]
    kinds = {r["kind"] for r in audit["rows"]}
    assert {"investigate", "write", "inventory", "decision", "integration", "brief"} <= kinds


def test_brief_and_readout_wording_for_one_expired_authorization():
    inv("P-1001", "w")
    brief = str(client.post("/api/session_brief", json={"session": "w", "audience": "executive"}).json())
    assert "1 was stuck." in brief and "record mismatch" not in brief
    assert "NCPDP SCRIPT" in brief and "NCDP " not in brief
    assert "refills was stuck" in client.get("/api/readout", params={"session_id": "w"}).json()["headline"]

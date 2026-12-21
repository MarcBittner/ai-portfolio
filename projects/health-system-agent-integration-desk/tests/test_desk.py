from fastapi.testclient import TestClient

from hsdesk import agent, engagement
from hsdesk.api import app
from hsdesk.audit import Audit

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
    for raw in ("P-1003", "555-0103", "A. Rivera", "M. Okafor"):
        assert raw not in blob


def test_write_needs_the_named_role_and_a_name():
    inv("P-1001")
    assert client.post("/api/approve", json={"session": "t", "patient": "P-1001", "role": "prescriber", "name": "Sam"}).status_code == 422
    assert client.post("/api/approve", json={"session": "t", "patient": "P-1001", "role": "prior-auth pharmacist", "name": " "}).status_code == 422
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

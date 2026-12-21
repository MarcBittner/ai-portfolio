from fastapi.testclient import TestClient

from dlintake import agent, engagement, ingest
from dlintake.api import app
from dlintake.audit import Audit

client = TestClient(app)


def inv(doc, sid="t"):
    return client.post("/api/investigate", json={"session": sid, "doc": doc}).json()


def test_extraction_reads_fields_from_free_text():
    ex = ingest.extract(ingest.DOCS["D-01"][1])
    assert (ex["patient"], ex["carc"], ex["claim"], ex["billed"], ex["claimed_cause"]) == ("P-1001", "197", "CLM-48211", 6420.0, "authorization expired")


def test_garbled_scan_is_not_guessed():
    assert ingest.extract(ingest.DOCS["D-06"][1])["confidence"] != "high"
    r = agent.investigate("D-06")
    assert r["cause"] == "unreadable document" and r["trace"] == [] and r["proposal"] is None


def test_each_document_gets_the_cause_the_systems_imply():
    got = {d: agent.investigate(d)["cause"] for d in ingest.DOCS}
    assert got == {
        "D-01": "authorization expired",
        "D-02": "diagnosis missing on order",
        "D-03": "eligibility lapsed",
        "D-04": "address mismatch",
        "D-05": "already resolved",
        "D-06": "unreadable document",
    }


def test_stale_letter_disagrees_with_the_systems():
    r = agent.investigate("D-05")
    assert r["extracted"]["claimed_cause"] == "authorization expired" and r["agrees"] is False and r["proposal"] is None
    assert agent.investigate("D-01")["agrees"] is True


def test_nothing_shown_contains_raw_identifiers():
    blob = str([agent.investigate(d) for d in ingest.DOCS]) + str(client.get("/api/overview").json())
    for raw in ("P-1003", "555-0103", "555-0140", "A. Rivera", "M. Okafor"):
        assert raw not in blob


def test_write_needs_the_named_role_and_a_name():
    inv("D-01")
    body = {"session": "t", "doc": "D-01"}
    assert client.post("/api/approve", json=body | {"role": "prescriber", "name": "Sam"}).status_code == 422
    assert client.post("/api/approve", json=body | {"role": "prior-auth pharmacist", "name": " "}).status_code == 422
    ok = client.post("/api/approve", json=body | {"role": "prior-auth pharmacist", "name": "Sam"})
    assert ok.status_code == 200 and ok.json()["executed"] == "claims.request_renewal"


def test_no_action_on_a_document_that_needs_none():
    inv("D-05", "u")
    assert client.post("/api/approve", json={"session": "u", "doc": "D-05", "role": "x", "name": "y"}).status_code == 409


def test_audit_chain_detects_tampering():
    a = Audit()
    a.add("a", "1")
    a.add("b", "2")
    assert a.valid()
    a.rows[0]["detail"] = "changed"
    assert not a.valid()


def test_low_confidence_gate_blocks_go_live():
    assert engagement.readiness(["phi", "minimum", "writes", "audit"])["verdict"] == "NOT READY"
    assert engagement.readiness(["phi", "minimum", "writes", "audit", "lowconf"])["verdict"] == "READY WITH OPEN ITEMS"
    assert engagement.readiness([c[0] for c in engagement.CHECKS])["verdict"] == "READY"


def test_readout_scales_with_monthly_volume_and_counts_only_this_session():
    for d in ("D-01", "D-05", "D-06"):
        inv(d, "r")
    a = client.get("/api/readout", params={"session_id": "r", "monthly": 400}).json()
    b = client.get("/api/readout", params={"session_id": "r", "monthly": 800}).json()
    assert (a["investigated"], a["stuck"], a["unreadable"]) == (3, 2, 1)
    assert a["monthly_hours_saved_estimate"] > 0
    assert abs(b["monthly_hours_saved_estimate"] - 2 * a["monthly_hours_saved_estimate"]) <= 1
    assert client.get("/api/readout", params={"session_id": "empty"}).json()["investigated"] == 0


def test_health_and_unknown_document():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/api/investigate", json={"session": "t", "doc": "D-99"}).status_code == 404

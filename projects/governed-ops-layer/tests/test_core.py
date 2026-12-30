from fastapi.testclient import TestClient

from opslayer import core
from opslayer.api import app

client = TestClient(app)


def action(state, kind, customer):
    return next(a for a in state["actions"] if a["kind"] == kind and a["customer"] == customer)


def approve(a, role):
    return {"op": "approve", "action": a["id"], "role": role}


def test_three_systems_join_and_one_record_waits_for_a_person():
    s = core.replay([])
    assert len(s["customers"]) == 5
    assert [u["id"] for u in s["unmatched"]] == ["INV-208"]
    linked = core.replay([{"op": "link", "record": "INV-208", "customer": "C3", "role": "coordinator"}])
    assert linked["unmatched"] == []
    assert action(linked, "remind", "C3")["status"] == "waiting"


def test_large_invoice_needs_finance():
    big = action(core.replay([]), "invoice", "C1")
    s = core.replay([approve(big, "coordinator")])
    assert action(s, "invoice", "C1")["status"] == "waiting"
    assert not s["writes"] and not s["audit"][-1]["ok"]
    s = core.replay([approve(big, "coordinator"), approve(big, "finance")])
    assert action(s, "invoice", "C1")["status"] == "done"
    assert s["impact"]["invoiced"] == 7400


def test_approving_twice_writes_once():
    a = action(core.replay([]), "invoice", "C1")
    s = core.replay([approve(a, "finance"), approve(a, "finance")])
    assert len(s["writes"]) == 1 and not s["audit"][-1]["ok"]


def test_overdue_with_open_complaint_is_held_not_chased():
    kinds = {a["kind"] for a in core.replay([])["actions"] if a["customer"] == "C2"}
    assert "hold" in kinds and "remind" not in kinds


def test_same_webhook_twice_changes_nothing():
    e = {"op": "event", "id": "evt-1", "job": "JOB-104"}
    once, twice = core.replay([e]), core.replay([e, e])
    assert action(once, "invoice", "C4")["status"] == "waiting"
    assert twice["actions"] == once["actions"] and not twice["audit"][-1]["ok"]


def test_audit_chain_breaks_when_an_entry_is_edited():
    s = core.replay([{"op": "event", "id": "evt-1", "job": "JOB-104"}, {"op": "event", "id": "evt-2", "job": "JOB-104"}])
    assert core.chain_ok(s["audit"])
    s["audit"][0]["text"] = "edited"
    assert not core.chain_ok(s["audit"])


def test_api_names_the_wrong_field():
    r = client.post("/api/replay", json={"ops": "x"})
    assert r.status_code == 422 and r.json()["field"] == "ops"
    r = client.post("/api/replay", json={"ops": [{"op": "approve", "action": "nope", "role": "boss"}]})
    assert r.status_code == 200 and r.json()["audit"][-1]["text"].startswith("Refused: role")
    assert client.get("/health").json() == {"ok": True} and "react" in client.get("/").text
    assert client.post("/api/replay", content=b"x" * 60_000).status_code == 413

import json

from fastapi.testclient import TestClient

from closeout import notes, rules
from closeout.app import app
from closeout.data import sample

client = TestClient(app)


def project(pid):
    client.post("/api/reset")
    return next(p for p in client.get("/api/portfolio").json()["projects"] if p["id"] == pid)


def test_each_sample_problem_is_found():
    codes = {pid: {b["code"] for b in rules.blockers(p)} for pid, p in sample().items() if p["stage"] == "open"}
    assert codes["P-24102"] == set()
    assert codes["P-24107"] == {"item:0", "sign"}
    assert codes["P-24111"] == {"total"}
    assert codes["P-24115"] == {"doc:delivery"}
    assert codes["P-24118"] == {"serial", "co:CO-2"}
    assert {"doc:commissioning", "doc:test_report", "action:0"} == codes["P-24121"]


def test_release_is_refused_until_every_item_is_resolved_then_closes():
    p = project("P-24118")
    base = f"/api/projects/{p['id']}"
    assert client.post(f"{base}/release").status_code == 409
    assert client.post(f"{base}/close").status_code == 409
    while p["blockers"]:
        p = client.post(f"{base}/resolve", json={"code": p["blockers"][0]["code"]}).json()
    assert p["status"] == "Ready to invoice"
    # approving the change order moved the expected total, so the order had to be corrected too
    assert p["order_amount"] == p["po_amount"] + 3150
    assert client.post(f"{base}/release").json()["status"] == "Invoiced"
    assert client.post(f"{base}/release").status_code == 409
    assert client.post(f"{base}/close").json()["status"] == "Closed"


def test_resolving_something_not_open_is_refused():
    project("P-24102")
    assert client.post("/api/projects/P-24102/resolve", json={"code": "sign"}).status_code == 409
    assert client.post("/api/projects/nope/resolve", json={"code": "sign"}).status_code == 404


def test_totals_report_and_chase_note():
    project("P-24102")
    body = client.get("/api/portfolio").json()
    assert sum(t["count"] for t in body["totals"].values()) == len(body["projects"])
    assert "P-24118" in client.get("/api/report.csv").text
    text = client.get("/api/projects/P-24107/chase-note").json()["text"]
    assert "M. Haddad:" in text and "not signed off" in text


def test_model_items_must_quote_the_note():
    note = "R. Vance will retest the B-phase insulation on Monday."
    reply = json.dumps([{"quote": "will retest the B-phase insulation", "text": "Retest B phase", "owner": "R. Vance",
                         "blocks_billing": True},
                        {"quote": "order a new breaker", "text": "Order breaker"}])
    items, source = notes.extract(note, "rep", chat=lambda *_: (reply, "test model"))
    assert [i["text"] for i in items] == ["will retest the B-phase insulation"] and "test model" in source


def test_model_failure_falls_back_to_rules():
    def down(*_):
        raise OSError("down")

    items, source = notes.extract("Haddad will retorque the lugs. Weather was fine.", "rep", chat=down)
    assert len(items) == 1 and items[0]["blocks_billing"] and "keyword rules" in source


def test_call_notes_add_actions_that_hold_the_invoice(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    project("P-24102")
    r = client.post("/api/projects/P-24102/call-notes", json={"note": "D. Okafor will retest the relay on Friday."})
    assert r.json()["added"] == 1 and r.json()["project"]["status"] == "Blocked"

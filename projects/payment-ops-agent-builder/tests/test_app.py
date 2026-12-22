from fastapi.testclient import TestClient

from opsagents import llm
from opsagents.agent import run_case
from opsagents.api import app
from opsagents.connectors import Systems
from opsagents.playbook import WORKFLOWS
from opsagents.seed import CASES

client = TestClient(app)

HOLD_RULE = {"when": [{"fact": "captured_charges", "op": "is", "value": "1"},
                      {"fact": "open_authorizations", "op": "at least", "value": "1"}],
             "then": "explain_hold"}


def as_visitor(name):
    return {"x-visitor": name}


def playbook(visitor, flow="investigation"):
    state = client.get("/api/state", headers=as_visitor(visitor)).json()
    return next(w for w in state["workflows"] if w["id"] == flow)["playbook"]


def fix(visitor):
    pb = playbook(visitor)
    pb["rules"].insert(0, HOLD_RULE)
    assert client.put("/api/workflows/investigation/playbook", json=pb, headers=as_visitor(visitor)).status_code == 200


def publish(visitor, flow="investigation"):
    assert client.post(f"/api/workflows/{flow}/test", headers=as_visitor(visitor)).json()["can_publish"]
    assert client.post(f"/api/workflows/{flow}/publish", headers=as_visitor(visitor)).status_code == 200
    return client.post(f"/api/workflows/{flow}/run", headers=as_visitor(visitor)).json()


def test_shipped_playbook_would_refund_a_card_hold_and_cannot_be_published():
    report = client.post("/api/workflows/investigation/test", headers=as_visitor("a")).json()
    failed = [r for r in report["results"] if not r["passed"]]
    assert [(r["case_id"], r["outcome"]) for r in failed] == [("INV-102", "refund_duplicate")]
    assert client.post("/api/workflows/investigation/publish", headers=as_visitor("a")).status_code == 409


def test_other_shipped_playbooks_pass_their_cases():
    for flow in ("reconciliation", "fraud", "underwriting"):
        report = client.post(f"/api/workflows/{flow}/test", headers=as_visitor("b")).json()
        assert report["passed"] == report["total"], flow


def test_added_rule_passes_and_queue_respects_the_limit():
    fix("c")
    queue = {c["id"]: c["run"] for c in publish("c")["queue"]}
    assert (queue["INV-201"]["status"], queue["INV-202"]["outcome"]) == ("done", "explain_hold")
    assert queue["INV-203"]["status"] == "needs approval"
    assert queue["INV-204"]["status"] == "with a person"
    writes = client.get("/api/state", headers=as_visitor("c")).json()["writes"]
    assert not any(w["case_id"] == "INV-203" for w in writes)


def test_approval_writes_once():
    fix("d")
    publish("d")
    url = "/api/workflows/investigation/cases/INV-203/approve"
    assert client.post(url, headers=as_visitor("d")).json()["status"] == "done"
    assert client.post(url, headers=as_visitor("d")).status_code == 409
    writes = client.get("/api/state", headers=as_visitor("d")).json()["writes"]
    assert [w["amount"] for w in writes if w["case_id"] == "INV-203"] == [2400.0]


def test_editing_after_the_test_blocks_publishing():
    fix("e")
    client.post("/api/workflows/investigation/test", headers=as_visitor("e"))
    pb = playbook("e")
    pb["approval_limit"] = 400
    client.put("/api/workflows/investigation/playbook", json=pb, headers=as_visitor("e"))
    assert client.post("/api/workflows/investigation/publish", headers=as_visitor("e")).status_code == 409


def test_limit_ceiling_and_tool_scope_are_enforced():
    pb = playbook("f")
    for change in ({"approval_limit": 10_000}, {"lookups": ["bank.account_summary"]}, {"lookups": ["shell.run"]}):
        response = client.put("/api/workflows/investigation/playbook", json={**pb, **change}, headers=as_visitor("f"))
        assert response.status_code == 422, change


def test_missing_record_goes_to_a_person():
    book = WORKFLOWS["investigation"]["start"]
    run = run_case(book, {"id": "INV-999", "title": "x", "amount": 5.0}, Systems())
    assert run["outcome"] == "escalate" and run["operation"] is None


def test_note_that_adds_to_the_evidence_is_rejected(monkeypatch):
    book = WORKFLOWS["investigation"]["start"]
    run = run_case(book, CASES["investigation"]["test"][0], Systems())
    monkeypatch.setattr(llm, "ask", lambda *a, **k: ("We will refund $900.00 to the customer today.", "model"))
    note = llm.case_note(run, "g")
    assert note["source"] == "template" and "not in the evidence" in note["reason"]
    for text in ("There are no captured charges for this order.", "I recommend paying the customer back."):
        monkeypatch.setattr(llm, "ask", lambda *a, text=text, **k: (text, "m"))
        assert llm.case_note(run, "g")["source"] == "template", text
    monkeypatch.setattr(llm, "ask", lambda *a, **k: ("Two captured charges of $84.00 were found for one order.", "m"))
    note = llm.case_note(run, "g")
    assert note["source"] == "m" and "Proposed: refund the duplicate charge." in note["text"]


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Payment ops agent builder" in client.get("/").text

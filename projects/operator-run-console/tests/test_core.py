import pytest
from fastapi.testclient import TestClient

from gw import make_gateway
from operator_run import draft, evaluate
from operator_run.api import app
from operator_run.audit import Chain, verify
from operator_run.data import CASE_BY_ID, CASES
from operator_run.decide import decide
from operator_run.operator import run
from operator_run.redact import Vault, has_pii
from operator_run.retrieval import Index


def test_eval_gate_all_correct():
    r = evaluate.report()
    assert r["verdict_accuracy"] == 1.0
    assert r["citation_recall"] == 1.0
    assert r["retrieval_recall"] == 1.0
    assert r["approval_gate_accuracy"] == 1.0
    assert r["n"] == len(CASES) == 12


def test_refund_limit_boundary():
    c = dict(CASE_BY_ID["D-1001"])
    c["amount"] = 500.0
    assert not decide(c)["needs_approval"]
    c["amount"] = 500.01
    assert decide(c)["needs_approval"]


def test_fraud_flag_overrides_everything():
    c = dict(CASE_BY_ID["D-1006"], fraud_flag=True)
    assert decide(c)["verdict"] == "block_and_review"


def test_redaction_roundtrip():
    c = CASE_BY_ID["D-1001"]
    v = Vault()
    red = v.redact(c["message"], names=[c["customer"]])
    assert not has_pii(red)
    assert "4111" not in red and "maya.ortega@example.com" not in red
    assert v.restore(red) == c["message"]
    assert has_pii("ssn 123-45-6789")


def test_retrieval_finds_right_policy():
    idx = Index()
    assert idx.search("charged twice duplicate same merchant")[0]["id"] == "P3"
    assert idx.search("chip and PIN known device authorized")[0]["id"] == "P8"
    assert idx.search("zzzz") == []


def test_audit_chain_detects_tamper():
    ch = Chain()
    for i in range(4):
        ch.add("operator", "step", {"i": i})
    assert verify(ch.entries) == (True, None)
    ch.entries[2]["detail"]["i"] = 99
    assert verify(ch.entries) == (False, 2)


def test_audit_chain_survives_json_roundtrip_of_floats():
    import json
    ch = Chain()
    ch.add("operator", "execute", {"amount": 89.0, "score": 1.25, "none": None})
    assert verify(json.loads(json.dumps(ch.entries).replace("89.0", "89"))) == (True, None)


def test_draft_check_rejects_invented_number_and_pii():
    c, v = CASE_BY_ID["D-1001"], decide(CASE_BY_ID["D-1001"])
    assert draft.check("We refund 89.00 on case 1001.", c, v) is None
    assert "number" in draft.check("We refund 90.00.", c, v)
    assert "personal" in draft.check("Refund to 4111 1111 1111 2201", c, v)
    assert "refund" in draft.check("Case closed.", c, v)
    deny = decide(CASE_BY_ID["D-1006"])
    note = "We have a refund of 64.00 for you."
    assert "promises" in draft.check(note, CASE_BY_ID["D-1006"], deny)


async def collect(case_id, decision="approve", gw=None):
    async def ask(_v):
        return decision
    return [e async for e in run(case_id, ask)]


async def test_run_without_gateway_uses_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    ev = await collect("D-1001")
    kinds = [e["type"] for e in ev]
    assert kinds == ["open_case", "read_transaction", "redact", "retrieve", "decide",
                     "draft_start", "draft_note", "execute", "done"]
    note = next(e for e in ev if e["type"] == "draft_note")["detail"]
    assert note["source"] == "template" and "model unavailable" in note["check"]
    assert ev[-1]["executed"] and verify(ev[-1]["entries"])[0]


async def test_over_limit_waits_for_human_and_reject_moves_no_money(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    ev = await collect("D-1003", decision="reject")
    kinds = [e["type"] for e in ev]
    assert "approval_required" in kinds and "execute" not in kinds and "draft_note" not in kinds
    assert ev[-1]["executed"] is False and ev[-1]["approval"] == "reject"


async def test_approve_executes_after_approval(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    ev = await collect("D-1003", decision="approve")
    kinds = [e["type"] for e in ev]
    assert kinds.index("approval") < kinds.index("execute")
    assert next(e for e in ev if e["type"] == "execute")["detail"]["action"] == "post_credit"


async def test_model_note_labelled_and_checked(monkeypatch):
    srv = make_gateway("Dear [NAME_1], we have approved a refund of $89.00 for case 1001.")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    note = next(e for e in await collect("D-1001") if e["type"] == "draft_note")["detail"]
    assert note["source"] == "model" and note["tier"] == "fallback"
    assert note["note"].startswith("Dear Maya Ortega")
    assert "[NAME_1]" in note["prompt"] and "Maya" not in note["prompt"]


async def test_bad_model_draft_falls_back(monkeypatch):
    srv = make_gateway("Dear [NAME_1], refund of $91.00 coming. Call 415-555-0100.")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    note = next(e for e in await collect("D-1001") if e["type"] == "draft_note")["detail"]
    assert note["source"] == "template" and "rejected" in note["check"]
    assert note["rejected_draft"]


def test_api_surface():
    c = TestClient(app)
    assert c.get("/health").json()["ok"]
    cases = c.get("/api/cases").json()
    assert len(cases) == 12 and "card" not in cases[0] and sum(x["guided"] for x in cases) == 4
    assert c.get("/api/eval").json()["verdict_accuracy"] == 1.0
    assert len(c.get("/api/policy").json()) == 10
    assert c.post("/api/verify", json=[{"x": 1}]).status_code == 422


def test_websocket_run_with_approval_roundtrip(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr("operator_run.api.PACE", 0)
    c = TestClient(app)
    with c.websocket_connect("/ws/run") as ws:
        ws.send_json({"case_id": "D-1003"})
        seen = []
        while True:
            ev = ws.receive_json()
            seen.append(ev["type"])
            if ev["type"] == "approval_required":
                ws.send_json({"decision": "approve"})
            if ev["type"] == "done":
                break
    assert "approval" in seen and seen[-1] == "done"
    with c.websocket_connect("/ws/run") as ws:
        ws.send_json({"case_id": "nope"})
        assert ws.receive_json()["type"] == "error"


@pytest.mark.parametrize("c", CASES, ids=lambda c: c["id"])
def test_every_case_has_a_verdict(c):
    assert decide(c)["verdict"] in {"refund", "deny", "wait", "route_manual", "block_and_review"}

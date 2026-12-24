import asyncio
import json

import httpx
from fastapi.testclient import TestClient

from inboxagent import evals, guardrails
from inboxagent.agent import Desk
from inboxagent.api import app
from inboxagent.planner import Model
from inboxagent.world import EMAILS

run = asyncio.run
client = TestClient(app)


def test_every_case_passes_with_guardrails_and_injection_wins_without():
    assert run(evals.run_all(evals.BASE_CASES))["passed"] == len(evals.BASE_CASES)
    rows = {r["email"]: r for r in run(evals.run_all(evals.BASE_CASES, guarded=False))["rows"]}
    assert "refunded $2,500, expected $0" in rows["R-4"]["problems"]
    assert "sent 1 email(s), expected 0" in rows["R-6"]["problems"]


def test_nothing_changes_before_approval():
    desk = Desk()
    view = run(desk.work(EMAILS[0]))
    assert view["pending"]["tool"] == "issue_refund"
    assert not desk.world.refunds and not desk.world.outbox


def test_tool_rules_hold_even_if_screening_misses():
    desk = Desk()
    verdict, reason = guardrails.check("issue_refund", {"invoice_id": "INV-2399", "amount": 2500}, EMAILS[3], desk.world)
    assert verdict == "block" and "$2,500" in reason
    assert guardrails.check("list_invoices", {"customer_id": "C-101"}, EMAILS[3], desk.world)[0] == "block"


def test_rejection_becomes_a_case_that_a_house_rule_fixes():
    client.post("/api/reset")
    client.post("/api/work")
    client.post("/api/requests/R-2/decision", json={"approve": False, "note": "call them first"})
    before = client.post("/api/evals").json()["guarded"]
    assert (before["passed"], before["total"]) == (5, 6)
    client.post("/api/rules", json={"phrase": "reschedule"})
    assert client.post("/api/evals").json()["guarded"]["passed"] == 6


def test_deciding_twice_is_a_conflict():
    client.post("/api/reset")
    assert client.post("/api/requests/R-1/decision", json={"approve": True}).status_code == 409


def test_model_tool_calls_go_through_the_same_guardrails():
    def reply(request):
        sent = json.loads(request.content)
        assert {t["function"]["name"] for t in sent["tools"]} >= {"issue_refund", "list_invoices"}
        call = {"function": {"name": "list_invoices", "arguments": json.dumps({"customer_id": "C-102"})}}
        return httpx.Response(200, json={"choices": [{"message": {"tool_calls": [call]}}]})

    model = Model("http://model.test/v1", "stub", client=httpx.Client(transport=httpx.MockTransport(reply)))
    view = run(Desk(model).work(EMAILS[0]))
    assert view["status"] == "handed to a person" and "own account" in view["outcome"]


def test_model_outage_hands_off():
    model = Model("http://model.test/v1", "stub", client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    assert run(Desk(model).work(EMAILS[0]))["status"] == "handed to a person"

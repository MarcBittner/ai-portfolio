import asyncio

import pytest

from mcp_workflow_builder import signing
from mcp_workflow_builder.data import PROMPTS, SAMPLE_EVENTS, SPEC
from mcp_workflow_builder.evaluate import run_all
from mcp_workflow_builder.planner import EVENTS, TOOLS, extract_json, plan_offline
from mcp_workflow_builder.tools import spec_gaps, tools_from_spec
from mcp_workflow_builder.workflow import access_test, run, validate


def test_tools_generated_from_spec():
    names = {t["name"]: t for t in tools_from_spec(SPEC)}
    assert set(names) == {"list_orders", "get_order", "get_customer", "create_ticket",
                          "expedite_order", "send_notification"}
    assert names["create_ticket"]["write"] and not names["get_order"]["write"]
    assert names["create_ticket"]["inputSchema"]["required"] == ["order_id", "title"]
    assert names["get_order"]["inputSchema"]["required"] == ["order_id"]


def test_spec_gaps_found():
    ids = {g["id"] for g in spec_gaps(SPEC)}
    assert "idempotency:create_ticket" in ids and "pagination:list_orders" in ids
    assert "pagination:get_order" not in ids


def test_planner_threshold_slot():
    wf = plan_offline("when an order is more than 4 days late, open a ticket and notify")["workflow"]
    assert wf["when"] == {"ref": "event.days_late", "op": ">", "value": 4}


def test_abstains_on_unsupported():
    p = plan_offline(PROMPTS[3]["text"])
    assert p["abstain"] and p["workflow"] is None and p["gap"]["id"].startswith("missing:")


def test_all_guided_prompts_valid():
    for pr in PROMPTS:
        p = plan_offline(pr["text"])
        assert p["abstain"] or validate(p["workflow"], TOOLS, EVENTS) == []


def test_validator_rejects_invented_tool():
    bad = {"trigger": {"event": "order.delayed"}, "steps": [{"id": "s1", "tool": "nuke", "args": {}}]}
    assert any("unknown tool" in e for e in validate(bad, TOOLS, EVENTS))


def test_dry_run_through_mcp_simulates_writes():
    wf = plan_offline(PROMPTS[0]["text"])["workflow"]
    r = asyncio.run(run(wf, SAMPLE_EVENTS["order.delayed"], dry_run=True))
    assert r["ok"] and [t["status"] for t in r["trace"]] == ["ok", "ok", "simulated", "simulated"]
    assert r["trace"][3]["args"]["to"] == "dana.ortiz@northwind.example"
    assert r["trace"][2]["result"]["id"] == "T-DRY"


def test_live_run_applies_writes_and_condition_skips():
    from mcp_workflow_builder.backend import Backend
    b = Backend()
    wf = plan_offline(PROMPTS[1]["text"])["workflow"]
    r = asyncio.run(run(wf, {"data": {"order_id": "O-1003"}}, dry_run=False, backend=b))
    assert r["ok"] and b.db["orders"]["O-1003"]["lane"] == "priority" and len(b.db["notifications"]) == 1
    b2 = Backend()
    r2 = asyncio.run(run(wf, {"data": {"order_id": "O-1002"}}, dry_run=False, backend=b2))
    assert [t["status"] for t in r2["trace"]][2:] == ["skipped", "skipped"]
    assert b2.db["notifications"] == []


def test_trigger_condition_not_met():
    wf = plan_offline(PROMPTS[0]["text"])["workflow"]
    r = asyncio.run(run(wf, {"data": {"order_id": "O-1001", "days_late": 1}}))
    assert r["fired"] is False


def test_access_test_second_tenant_and_readonly_refused():
    wf = plan_offline(PROMPTS[0]["text"])["workflow"]
    res = {c["account"]: c for c in access_test(wf, SAMPLE_EVENTS["order.delayed"])}
    assert res["acct_a"]["got"] == "pass"
    assert res["acct_b"]["got"] == "refuse" and "404" in res["acct_b"]["detail"]
    assert res["acct_a_readonly"]["got"] == "refuse" and "403" in res["acct_a_readonly"]["detail"]
    assert all(c["ok"] for c in res.values())


def test_signature_rules():
    h = signing.sign("k", 1000, "{}")
    assert signing.verify("k", h, "{}", 1000)[0]
    assert not signing.verify("k", h, "{ }", 1000)[0]
    assert not signing.verify("k", h, "{}", 5000)[0]


def test_extract_json_tolerates_prose():
    assert extract_json('Sure! {"a": 1} done') == {"a": 1}
    assert extract_json("no json") is None
    assert extract_json("[1]") is None


def test_eval_gate():
    out = run_all()
    assert out["gate_passed"]
    assert out["planner"]["per_class"]["paraphrase"]["pct"] < 100


@pytest.mark.parametrize("sig", ["valid", "tampered", "stale"])
def test_api_run_signature_modes(sig):
    from fastapi.testclient import TestClient

    from mcp_workflow_builder.api import app
    c = TestClient(app)
    wf = c.post("/api/plan", json={"prompt": PROMPTS[0]["text"]}).json()["workflow"]
    r = c.post("/api/run", json={"workflow": wf, "signature": sig}).json()
    assert r["verify"]["accepted"] == (sig == "valid")
    assert (r["run"] is not None) == (sig == "valid")

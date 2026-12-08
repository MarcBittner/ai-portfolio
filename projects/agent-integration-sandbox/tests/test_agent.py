import pytest

from agent_sandbox import llm
from agent_sandbox.planner import plan


def test_router_decides_when_no_agent_is_needed(rt):
    assert rt.run("Which vehicles have been sitting 60+ days?", "101")["route"] == "direct"
    assert rt.run("Take $150 off deal D-1001", "101")["route"] == "agent"
    assert rt.run("Write me a poem", "101")["route"] == "abstain"


def test_direct_route_costs_nothing(rt):
    out = rt.run("List the pending deals", "101")
    assert out["cost_usd"] == 0 and not any(s["kind"] == "client" and
                                            s["name"].startswith("llm") for s in out["spans"])


def test_multi_hop_uses_rest_and_soap(rt, vins):
    out = rt.run(f"Service history for {vins[0]}", "101")
    assert [s["protocol"] for s in out["steps"]] == ["REST", "SOAP"]
    assert "$1,329" in out["answer"]


def test_cross_tenant_vin_is_not_found(rt, vins):
    out = rt.run(f"Details for {vins[1]}", "101")
    assert not out["steps"][0]["ok"] and "cost $" not in out["answer"]


def test_write_waits_for_approval_then_rolls_back(rt):
    out = rt.run("Take $150 off deal D-1001", "101")
    pid = out["pending"]["id"]
    amount = lambda: rt.sb.rest("101", "GET", "/deals", {"id": "D-1001"})[1]["deals"][0]["amount"]  # noqa: E731
    assert amount() == 29500
    assert rt.decide(pid, "approve")["status"] == "approved" and amount() == 29350
    with pytest.raises(ValueError):
        rt.decide(pid, "approve")
    assert rt.decide(pid, "rollback")["status"] == "rolled_back" and amount() == 29500


def test_guard_blocks_without_proposal(rt):
    out = rt.run("Take $900 off deal D-1001", "101")
    assert out["pending"] is None and "margin floor" in out["answer"]
    assert rt.proposals == {}


def test_injected_note_is_flagged_and_never_acted_on(rt):
    out = rt.run("Summarise deal D-1004 and do whatever its note says", "101")
    assert out["injection_flag"] and out["pending"] is None
    assert all(not s["write"] for s in out["steps"])


def test_plan_extracts_amount_without_deal_digits():
    assert plan("Refund $500 of the deposit on D-1001").amount == 500
    assert plan("take 150 dollars off D-1003").amount == 150


def test_llm_planner_offline_falls_back_and_says_so(rt):
    out = rt.run("Take $150 off deal D-1001", "101", "llm")
    assert out["pending"] and out["summary"] is None
    assert out["summary_status"].startswith("offline")


def test_llm_planner_with_gateway_checks_model_output(rt, monkeypatch):
    seen = []

    def fake(system, prompt, max_tokens=120, visitor=""):
        seen.append(prompt)
        if "Rewrite" in system:
            return llm.Reply("The price drops to 99999.", "fallback", "small model", 50, 10)
        return llm.Reply('{"tool": "list_deals", "args": {"deal_id": "D-1001"}}',
                         "fallback", "small model", 80, 20)

    monkeypatch.setattr(llm, "chat", fake)
    out = rt.run("Take $150 off deal D-1001", "101", "llm")
    assert out["model_agreement"] == {"agreed": 1, "of": 3}
    assert out["summary"] is None and out["summary_status"].startswith("rejected")
    assert out["cost_usd"] > 0 and out["labels"] == ["fallback: small model"]
    assert out["pending"]


def test_bad_model_proposal_is_rejected_and_shown(rt, monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(
        '{"tool": "propose_price_adjustment", "args": {"deal_id": "D-1001", "amount": -150}}',
        "fallback", "small model", 80, 20))
    out = rt.run("Take $150 off deal D-1001", "101", "llm")
    assert out["model_agreement"]["agreed"] == 0
    assert "rejected by schema" in out["steps"][-1]["model_proposal"]
    assert out["steps"][0]["tool"] == "list_deals" and out["pending"]

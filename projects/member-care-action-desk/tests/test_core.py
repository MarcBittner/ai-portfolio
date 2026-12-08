import pytest

from care_desk import agent, controls, evals, fhir, retrieval
from care_desk.data import MEMBERS, TENANTS
from care_desk.gaps import find_gaps, pdc


def test_current_config_passes_gate_and_weakened_ones_do_not():
    assert evals.gate("current")["ship"]
    assert not evals.gate("faster-outreach")["ship"]
    assert not evals.gate("richer-messages")["ship"]


def test_pdc_does_not_double_count_early_refills():
    fill = lambda d: {"whenHandedOver": d, "daysSupply": {"value": 30}}  # noqa: E731
    assert pdc([fill("2026-10-02"), fill("2026-10-02")]) == 1.0
    assert pdc([fill("2026-10-02")]) == 0.5


def test_same_member_different_plan_bar():
    bundle = MEMBERS["bp-001"]["bundle"]
    assert [g["type"] for g in find_gaps(bundle, TENANTS["bluepeak"])] == ["adherence"]
    assert find_gaps(bundle, TENANTS["northwind"]) == []


def test_invalid_bundle_proposes_nothing():
    out = agent.run("nw-004", "northwind", use_model=False)
    assert out["status"] == "rejected" and out["actions"] == []
    assert fhir.validate({"resourceType": "Bundle", "entry": "x"})


def test_other_tenant_is_not_reachable():
    with pytest.raises(KeyError):
        agent.run("nw-001", "bluepeak", use_model=False)
    assert all(h["id"].startswith("BP-") for h in retrieval.search("bluepeak", "refill adherence", k=10))


def test_unsafe_model_draft_is_replaced(monkeypatch):
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: agent.llm.Reply("Hi Rosa, your diabetes medicine metformin is late, please refill it today.", "fallback", "small model"))
    action = agent.run("nw-001", "northwind")["actions"][0]
    assert "metformin" not in action["message"] and action["rejected_model_text"]
    assert all(c["ok"] for c in action["checks"])


def test_night_send_is_blocked():
    actions = agent.run("nw-001", "northwind", hour=22, use_model=False)["actions"]
    assert {a["decision"] for a in actions} == {"blocked"}
    assert controls.OPT_OUT in actions[0]["message"]

import pytest

from agrd import core
from agrd.data import DEFAULT_WEIGHTS


def ids(ranked):
    return [r["id"] for r in ranked]


def test_default_ranking_puts_enforcement_and_evidence_first():
    assert set(ids(core.rank(DEFAULT_WEIGHTS))[:2]) == {"A3", "A5"}


def test_weights_change_the_order():
    ease_only = {"demand": 0, "revenue": 0, "impact": 0, "ease": 1}
    assert ids(core.rank(ease_only))[0] == "A7"
    assert ids(core.rank(DEFAULT_WEIGHTS))[0] != "A7"


def test_zero_weights_rejected():
    with pytest.raises(ValueError):
        core.rank({"demand": 0, "revenue": 0, "impact": 0, "ease": 0})


def test_customer_signal_moves_an_item_up():
    base = {r["id"]: r["rank"] for r in core.rank(DEFAULT_WEIGHTS)}
    moved = {r["id"]: r["rank"] for r in core.rank(DEFAULT_WEIGHTS, {"A4": 3})}
    assert moved["A4"] < base["A4"]


def test_plan_never_exceeds_monthly_capacity_and_defers_the_rest():
    ranked = core.rank(DEFAULT_WEIGHTS)
    p = core.plan(ranked, 6)
    for m in p["months"]:
        assert sum(i["effort"] for i in m["items"]) + m["free_weeks"] == 6
    placed = {i["id"] for m in p["months"] for i in m["items"]}
    assert placed | {d["id"] for d in p["deferred"]} == set(ids(ranked))
    assert placed.isdisjoint(d["id"] for d in p["deferred"])


def test_small_capacity_defers_big_items():
    p = core.plan(core.rank(DEFAULT_WEIGHTS), 2)
    assert {"A1", "A5"} <= {d["id"] for d in p["deferred"]}


def test_translate_supported_and_unsupported():
    ok = core.translate("P1", "coding_agent")
    assert ok["supported"] and ok["control"]["enforcement_point"] == "agent runtime"
    bad = core.translate("P1", "chat")
    assert not bad["supported"] and "Coding agents" in bad["use_instead"][0]


def test_reporting_only_integration_states_the_gap():
    r = core.translate("P5", "cloud_logs")
    assert r["supported"] and any(x.startswith("Gap") for x in r["requirements"])


@pytest.mark.parametrize("agent,tool,scope,decision,policy", [
    ("code-review-bot", "read_file", "repo/src/app.py", "allow", "P1,P2"),
    ("code-review-bot", "run_shell", "repo/src", "deny", "P1"),
    ("release-agent", "read_file", "repo/secrets", "deny", "P2"),
    ("release-agent", "read_file", "repo/srcx", "deny", "P2"),
    ("scratch-agent", "read_file", "repo/tmp", "deny", "P4"),
    ("ghost", "read_file", "repo/src", "deny", "P4"),
])
def test_runtime_check(agent, tool, scope, decision, policy):
    log = []
    r = core.check_call(agent, tool, scope, log)
    assert (r["decision"], r["policy"]) == (decision, policy)
    assert log == [r]

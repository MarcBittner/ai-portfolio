import pytest

from failmode import agent, failures, policy, sim
from failmode.runbooks import INDEX
from failmode.telemetry import KEYS, generate
from failmode.topology import BUDGET_MIN, FLOWS, TENANTS


def test_tenant_shares_and_flow_weights_sum_to_one():
    assert sum(t["share"] for t in TENANTS.values()) == pytest.approx(1.0)
    assert sum(f["weight"] for f in FLOWS.values()) == pytest.approx(1.0)
    assert pytest.approx(4.32) == BUDGET_MIN


def test_idp_outage_only_hits_tenants_on_that_provider():
    r = sim.simulate(failures.FAILURES["idp_outage"])
    hit = {t for t, v in r["tenants"].items() if v["status"] != "ok"}
    assert hit == {"t1", "t3"}
    assert r["flows"]["password_login"] == 100.0
    assert r["flows"]["sso_login"] < 100.0


def test_cache_absorbs_a_short_outage_but_not_a_long_one():
    short = {**failures.FAILURES["db_failover"], "duration": 4}
    assert sim.simulate(short)["flows"]["authz_check"] == 100.0
    assert sim.simulate(failures.FAILURES["db_failover"])["flows"]["authz_check"] < 100.0


def test_no_failure_means_no_burn():
    assert sim.simulate(None)["failed_pct"] == 0.0


@pytest.mark.parametrize("key", list(failures.FAILURES))
def test_every_mitigation_helps_and_is_simulated_not_asserted(key):
    f = failures.FAILURES[key]
    before = sim.simulate(f)["budget_burn_pct"]
    assert before > 0
    for mk in f["mitigations"]:
        assert sim.simulate(f, [failures.MITIGATIONS[mk]])["budget_burn_pct"] < before


def test_isolating_the_noisy_tenant_confines_the_storm():
    f = failures.FAILURES["rate_limit_storm"]
    r = sim.simulate(f, [failures.MITIGATIONS["per_tenant_limits"]])
    assert {t for t, v in r["tenants"].items() if v["status"] != "ok"} == {"t5"}


def test_budget_burn_is_failed_share_times_minutes():
    r = sim.simulate(failures.FAILURES["key_rotation"])
    assert r["budget_burn_min"] == pytest.approx(r["failed_pct"] / 100 * r["duration"], abs=0.01)


def test_mitigation_not_listed_for_a_failure_is_ignored():
    _, mits = failures.resolve("idp_outage", ["db_proxy", "extend_idp_grace"])
    assert [m["title"] for m in mits] == [failures.MITIGATIONS["extend_idp_grace"]["title"]]


@pytest.mark.parametrize("key", [k for k in KEYS if k != "false_alarm"])
def test_root_cause_found_and_evidence_resolves(key):
    inv = agent.investigate(key)
    assert inv["root_cause"] == key and inv["verdict"] == "root_cause"
    ids = {e["id"] for e in inv["evidence"]}
    assert inv["cites"] and set(inv["cites"]) <= ids
    assert sum(1 for h in inv["hypotheses"] if h["confirmed"]) == 1
    assert inv["recommendations"][0]["runbook"]["id"].startswith("RB-")


def test_false_alarm_is_no_action_with_no_recommendation():
    inv = agent.investigate("false_alarm")
    assert inv["verdict"] == "no_action" and inv["root_cause"] is None and inv["recommendations"] == []
    assert inv["cites"]


def test_agent_does_not_pick_a_cause_when_signature_is_weakened():
    t = generate("key_rotation")
    t.events.clear()
    tools = agent.Tools(t)
    ok, _ = tools.event("key_rotation", 10)
    assert not ok


def test_variants_change_onset_but_not_the_answer():
    onsets = {generate("db_failover", s).onset for s in range(8)}
    assert len(onsets) > 1
    assert all(agent.investigate("db_failover", s)["root_cause"] == "db_failover" for s in range(8))


def test_runbook_retrieval_prefers_the_matching_section():
    assert INDEX.search("jwks cache ttl stale key refresh", 1)[0]["id"] == "RB-02"
    assert INDEX.search("session store redis failover promote replica", 1)[0]["id"] == "RB-04"


@pytest.mark.parametrize("s", policy.SAMPLES)
def test_policy_samples(s):
    assert policy.check(s["agent"], s["action"], s["tenant"], s["degraded"])["decision"] == s["expect"]


def test_policy_denies_unknown_agent_and_action():
    assert policy.check("ghost", "users:read", "t1")["rule"] == "P1"
    assert policy.check("support-agent", "users:delete", "t1")["rule"] == "P2"

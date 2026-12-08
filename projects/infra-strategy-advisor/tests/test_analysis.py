import math

from stratadv import analysis as an
from stratadv import fleet as fl
from stratadv import roadmap as rm


def test_error_budget_math():
    b = {r["tenant"]: r for r in an.budgets()}
    assert b["vault-sync"]["budget_min"] == 21.6
    assert b["vault-sync"]["remaining_pct"] == 44.0
    assert b["edge-gateway"]["status"] == "frozen"
    assert b["sso-bridge"]["status"] == "watch"
    assert b["notif-worker"]["status"] == "no_slo"


def test_cost_levers_never_exceed_spend_and_exclude_tier1_spot():
    c = an.cost()
    assert c["rightsize_usd"] + c["spot_usd"] < c["total_usd"]
    tier1 = {t for t, v in fl.TENANTS.items() if v["tier"] == 1}
    assert all(t["spot_usd"] == 0 for t in c["tenants"] if t["tenant"] in tier1)
    assert c["total_usd"] == math.fsum(t["usd"] for t in fl.TENANTS.values())


def test_commitment_is_sized_after_sizing():
    c = an.cost()
    assert c["commit_add_usd"] == round(max(0, fl.COMMIT_TARGET * c["steady_on_demand_usd"] - fl.CURRENT_COMMIT_USD))


def test_upgrade_waves_order_and_freeze_gate():
    u = an.upgrades()
    envs = [next(c["env"] for c in u["clusters"] if c["cluster"] == w["cluster"]) for w in u["waves"] if w["gate"] == "go"]
    assert envs == sorted(envs, key={"stage": 0, "dr": 1, "prod": 2}.get)
    held = [w for w in u["waves"] if w["gate"] == "hold"]
    assert {w["cluster"] for w in held} == {"prod-usw2-a", "prod-use1-a"}
    assert u["waves"][-1]["gate"] == "hold"
    assert set(u["urgent"]) == {"prod-use1-b", "dr-usw2"}


def test_identity_findings_cover_each_kind():
    f = {x["id"]: x for x in an.identity()}
    assert f["ID-audit-pipeline-key"]["severity"] == "high"
    assert f["ID-notif-worker-key"]["severity"] == "medium"
    assert "billing-sync" in f["ID-sso-bridge-shared"]["finding"]
    assert "ID-report-batch-wild" in f


def test_rank_follows_weights_and_commit_waits():
    fin = [i["id"] for i in rm.rank(rm.PRESETS["finance"])]
    sec = [i["id"] for i in rm.rank(rm.PRESETS["security"])]
    assert fin[0] == "rightsize" and sec[0] == "identity"
    for order in (fin, sec, [i["id"] for i in rm.rank((1, 1, 1))]):
        assert order.index("commit") > max(order.index("rightsize"), order.index("spot"))


def test_zero_weights_fall_back_to_equal():
    assert [i["id"] for i in rm.rank((0, 0, 0))] == [i["id"] for i in rm.rank((1, 1, 1))]


def test_template_passes_its_own_checker():
    from stratadv import llm

    r = rm.rank((1, 1, 1))
    fs = rm.facts(r)
    assert llm.check_cited(rm.template(r, fs), fs) == ""

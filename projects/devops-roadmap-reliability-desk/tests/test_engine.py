import pytest

from devops_desk import engine, ops
from devops_desk.bad import BAD_PLANS
from devops_desk.domain import BY_ID, DISCIPLINES, SBY_ID, SCENARIOS, capacity


def test_capacity_splits_strategy_and_operations():
    cap = capacity(SBY_ID["steady-quarter"])
    assert cap["gross"] == 11.0
    assert cap["oncall_cost"] == 1.65
    assert cap["ops_reserve"] == 1.5
    assert cap["strategic"] == 7.85
    assert cap["ops_share_pct"] == 28.6


def test_incident_quarter_shrinks_strategic_capacity():
    steady = capacity(SBY_ID["steady-quarter"])["strategic"]
    incident = capacity(SBY_ID["incident-quarter"])["strategic"]
    assert incident < steady
    assert SBY_ID["incident-quarter"]["oncall_load"] == 2.0


def test_decisions():
    assert engine.decision(BY_ID["reporting-store"]) == "leave to product team"
    assert engine.decision(BY_ID["posture-drift"]) == "buy"
    assert engine.decision(BY_ID["service-template"]) == "build"
    assert engine.decision(BY_ID["gitops-delivery"]) == "build"


def test_cost_adds_dr_variant_only_under_dr_commitment():
    steady, dr = SBY_ID["steady-quarter"], SBY_ID["dr-commitment"]
    assert engine.cost(BY_ID["gitops-delivery"], steady) == 1.5
    assert engine.cost(BY_ID["gitops-delivery"], dr) == 2.0
    assert engine.cost(BY_ID["posture-drift"], steady) == 0.8


def test_plan_funds_all_three_disciplines_and_passes_check():
    for s in SCENARIOS:
        p = engine.plan(s)
        counts = {d: p["discipline_split"][d]["count"] for d in DISCIPLINES}
        assert all(c >= 1 for c in counts.values()), (s["id"], counts)
        res = engine.check(s, p["order"])
        assert res["spent"] <= res["capacity"] + 1e-9
        assert sum(res["discipline_split"].values()) == len(p["order"])


def test_required_items_follow_commitments():
    audit = engine.plan(SBY_ID["regulated-audit"])
    assert "audit-evidence" in audit["order"]
    assert "iam-least-priv" in audit["order"]
    dr = engine.plan(SBY_ID["dr-commitment"])
    assert "restore-drills" in dr["order"]
    incident = engine.plan(SBY_ID["incident-quarter"])
    assert "alert-tuning" in incident["order"]
    assert "oncall-alerting" in incident["order"]


def test_dr_commitment_blocks_item_without_dr_path():
    p = engine.plan(SBY_ID["dr-commitment"])
    row = next(r for r in p["rows"] if r["id"] == "recording-archive")
    assert row["outcome"] == "off the roadmap"
    assert "no path into disaster recovery" in row["note"].lower()
    steady = engine.plan(SBY_ID["steady-quarter"])
    assert engine.env_status(BY_ID["recording-archive"], "dr", SBY_ID["steady-quarter"])["status"] == "not ready"
    assert next(r for r in steady["rows"] if r["id"] == "recording-archive")["outcome"] in ("next quarter", "in")


def test_environment_matrix_gates_and_dr_variants():
    p = engine.plan(SBY_ID["dr-commitment"])
    m = p["matrix"]["gitops-delivery"]
    assert m["prod"]["status"] == "ship with a gate"
    assert m["dr"]["status"] == "ship with a DR variant"
    assert p["matrix"]["restore-drills"]["dr"]["status"] == "ship"
    assert p["matrix"]["service-template"]["dev"]["status"] == "ship"


def test_check_rejects_unknown_and_empty():
    s = SBY_ID["steady-quarter"]
    with pytest.raises(engine.Rejected, match="unknown initiative"):
        engine.check(s, ["no-such-item"])
    with pytest.raises(engine.Rejected, match="funds nothing"):
        engine.check(s, [])


def test_bad_plans_each_rejected_with_reason():
    expected = {
        "all-devops": "three disciplines",
        "overcapacity": "engineer-quarters",
        "dependency-skipped": "depends on",
        "audit-shortcut": "required this quarter",
        "dr-blinded": "no path into disaster recovery",
        "product-team-work": "product team",
        "incident-shortcut": "required this quarter",
    }
    assert {b["id"] for b in BAD_PLANS} == set(expected)
    for b in BAD_PLANS:
        with pytest.raises(engine.Rejected) as exc:
            engine.check(SBY_ID[b["scenario"]], b["picks"])
        assert expected[b["id"]] in str(exc.value), (b["id"], str(exc.value))


def test_check_rejects_missing_required_and_blocked_item():
    with pytest.raises(engine.Rejected, match="required this quarter"):
        engine.check(SBY_ID["regulated-audit"], ["service-template", "secrets-rotation", "restore-drills"])
    with pytest.raises(engine.Rejected, match="no path into disaster recovery"):
        engine.check(SBY_ID["dr-commitment"], ["restore-drills", "recording-archive", "service-template", "secrets-rotation"])


def test_ops_attaches_when_asked_through_plan_order():
    p = engine.plan(SBY_ID["steady-quarter"])
    card = ops.scorecard(p["order"])
    assert card["rotations"]
    assert card["paging"]["today"] == 84

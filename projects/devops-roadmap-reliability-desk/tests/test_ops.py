from devops_desk import ops
from devops_desk.domain import SBY_ID

STEADY = SBY_ID["steady-quarter"]
ALL_ITEMS = ["service-template", "pipeline-speed", "gitops-delivery", "terraform-platform", "deploy-automation", "oncall-alerting", "alert-tuning", "migration-gate", "restore-drills", "secrets-rotation"]


def test_dr_readiness_needs_restore_drills():
    today = ops.scorecard([])["dr"]
    assert today["today"]["ready"] is False
    assert any("148 days" in r for r in today["today"]["reasons"])
    assert today["after"]["ready"] is False
    planned = ops.scorecard(["restore-drills"])["dr"]
    assert planned["after"]["ready"] is True
    assert planned["after"]["failover_drilled"] is True
    assert planned["closed_by"] == "restore-drills"


def test_oncall_coverage_gaps_close_with_oncall_program():
    plain = ops.scorecard([])
    assert sum(1 for r in plain["rotations"] if r["gap_today"]) == 2
    assert any("on-call coverage" in g for g in plain["gaps_today"])
    trained = ops.scorecard(["oncall-alerting"])
    assert all(not r["gap_after"] for r in trained["rotations"])
    assert not any(g.startswith("on-call coverage") for g in trained["gaps_remaining"])


def test_paging_needs_tuning_to_meet_target():
    program_only = ops.scorecard(["oncall-alerting"])["paging"]
    assert program_only["after"] == 67
    assert program_only["meets_target"] is False
    tuned = ops.scorecard(["oncall-alerting", "alert-tuning"])["paging"]
    assert tuned["after"] == 25
    assert tuned["meets_target"] is True
    assert tuned["causes"][0]["pages_after"] == 9


def test_follow_through_keeps_unowned_and_overdue_actions_as_gaps():
    card = ops.scorecard(ALL_ITEMS)
    assert card["follow_through"]["unowned"] == 2
    assert card["follow_through"]["overdue"] == 1
    assert card["follow_through"]["closed_by_plan"] == 3
    assert any("without an owner" in g for g in card["gaps_remaining"])
    assert any("overdue" in g for g in card["gaps_remaining"])


def test_action_after_state_closes_with_funded_item():
    inc = next(i for i in ops.scorecard(["gitops-delivery"])["incidents"] if i["id"] == "INC-2411")
    a2 = next(a for a in inc["actions"] if a["id"] == "A-2")
    a1 = next(a for a in inc["actions"] if a["id"] == "A-1")
    assert a2["after_state"] == "closes this quarter"
    assert "no owner" in a2["gaps"]
    assert a1["after_state"] == "open"
    assert a1["state"] == "overdue"


def test_steady_plan_closes_dr_gap_only_and_incident_closes_four():
    from devops_desk import engine

    steady = engine.plan(STEADY)
    card = ops.scorecard(steady["order"])
    assert len(card["gaps_today"]) == 6
    assert len(card["gaps_closed"]) == 1
    assert any("disaster recovery" in g for g in card["gaps_closed"])
    incident = engine.plan(SBY_ID["incident-quarter"])
    icard = ops.scorecard(incident["order"])
    assert len(icard["gaps_closed"]) == 4
    assert len(icard["gaps_remaining"]) == 2


def test_dora_moves_only_with_funded_items():
    base = {m["key"]: m for m in ops.dora([])["metrics"]}
    assert base["deploy_frequency"]["before"] == "2.0/week"
    assert base["deploy_frequency"]["after"] == "2.0/week"
    assert base["lead_time"]["before"] == "6.5 days"
    assert base["mttr"]["after"] == "4.5 hours"
    moved = {m["key"]: m for m in ops.dora(["gitops-delivery", "deploy-automation", "service-template", "alert-tuning"])["metrics"]}
    assert moved["deploy_frequency"]["after"] == "12.0/week"
    assert moved["lead_time"]["after"] == "2.6 days"
    assert moved["change_failure_rate"]["after"] == "13%"
    assert moved["mttr"]["after"] == "1.9 hours"


def test_delivery_path_steady_is_partly_manual_and_names_closing_items():
    from devops_desk import engine

    order = engine.plan(STEADY)["order"]
    d = ops.delivery_path(order, "schema-migration")
    assert d["verdict"] == "partly manual"
    status = {s["name"]: s for s in d["steps"]}
    assert status["Pull-request checks"]["status"] == "pass"
    assert status["Migration gate"]["status"] == "manual"
    assert "migration-gate" in status["Migration gate"]["needs"]
    ids = [x["id"] for x in d["closes_with"]]
    assert "migration-gate" in ids
    assert "oncall-alerting" in ids


def test_delivery_path_fully_automated_with_all_items():
    d = ops.delivery_path(ALL_ITEMS, "schema-migration")
    assert d["verdict"] == "fully automated"
    assert d["manual_steps"] == 0
    assert d["closes_with"] == []


def test_delivery_path_skips_migration_steps_for_plain_hotfix():
    d = ops.delivery_path(ALL_ITEMS, "session-hotfix")
    names = [s["name"] for s in d["steps"]]
    assert "Migration gate" not in names
    assert "Migration completion" not in names
    assert "Infrastructure plan" not in names
    assert "Production promotion" in names


def test_delivery_path_unknown_change_raises():
    try:
        ops.delivery_path([], "nope")
    except KeyError:
        return
    raise AssertionError("expected KeyError")

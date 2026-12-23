import pytest

from woreport import data, rules


def test_usage_totals_match_resources():
    rows = rules.resources({}, {})
    assert sum(u["cost_to_date"] for u in rules.usage(rows)) == sum(r["cost_to_date"] for r in data.RESOURCES)


def test_tag_fix_moves_cost_to_work_order():
    before = rules.tagging(rules.resources({}, {}))
    rows = rules.resources({"vm-gpu-training": {"WorkOrder": "WO-002", "Owner": "platform"}}, {})
    after = rules.tagging(rows)
    assert before["unattributed_dollars"] - after["unattributed_dollars"] == 8900
    assert after["compliant"] == before["compliant"] + 1


def test_placement_flags_below_and_above_and_clears_after_move():
    found = {p["id"]: p for p in rules.placement(rules.resources({}, {}))}
    assert found["eks-partner-gateway"]["status"] == "violation"
    assert found["aks-notebooks"]["status"] == "overpaying"
    assert found["aks-notebooks"]["monthly_change"] < 0
    moves = {p["id"]: p["move_to"] for p in found.values()}
    assert rules.placement(rules.resources({}, moves)) == []


def test_reservation_shortfall_and_overrun():
    by = {r["work_order"]: r for r in rules.reservations(rules.resources({}, {}))}
    assert by["WO-003"]["unused_dollars"] == round((60000 - 45150) * 0.19)
    assert by["WO-001"]["over_commit_hours"] == 105000 - 90000


def test_sample_plan_findings():
    found = rules.check_plan(data.SAMPLE_PLAN)
    assert sorted(f["control"] for f in found) == ["AC-4", "AC-6", "SC-7", "SC-7", "SC-8"]
    assert rules.poam_csv(found).count("\n") == 6


@pytest.mark.parametrize("plan", [{}, [], {"resource_changes": [{"address": "x"}]}, {"resource_changes": [1]}])
def test_bad_plan_is_rejected(plan):
    with pytest.raises(ValueError):
        rules.check_plan(plan)


def test_tag_patch_is_hcl():
    patch = rules.tag_patch({"vm-gpu-training": {"WorkOrder": "WO-002"}})
    assert patch == 'locals {\n  tag_fixes = {\n    "vm-gpu-training" = {\n      WorkOrder = "WO-002"\n    }\n  }\n}\n'

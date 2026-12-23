import json

import pytest

from bidinfra import data, engine


def status(rows):
    return {r["id"]: r["status"] for r in rows}


def test_quiet_day_is_on_time():
    assert set(status(engine.assess([])).values()) == {"ok"}


def test_dependencies_are_transitive():
    east = data.BIDS[0]
    assert engine.bid_uses(east, "network")
    assert engine.bid_uses(east, "secrets")
    assert not engine.bid_uses(east, "vpn")


def test_morning_eks_upgrade_misses_bids_and_offers_a_later_start():
    outages = [("eks", 540, 90)]
    rows = status(engine.assess(outages))
    assert rows["east"] == "missed"
    assert rows["realtime"] == "ok"
    later = engine.safe_start(outages)
    assert later is not None and later > 540
    assert set(status(engine.assess([("eks", later, 90)])).values()) == {"ok"}


def test_slack_uses_the_longest_healthy_gap():
    bid = {"ready": 0, "deadline": 200, "minutes": 60}
    assert engine.slack(bid, []) == 140
    assert engine.slack(bid, [(100, 130)]) == 40
    assert engine.slack(bid, [(50, 180)]) == -10


def test_sample_plan_maps_resources_and_skips_no_op():
    changes, unknown = engine.read_plan(data.SAMPLE_PLAN)
    assert {c["component"] for c in changes} == {"eks", "snowflake", "network"}
    assert unknown == []
    node = next(c for c in changes if c["component"] == "eks")
    assert node["destructive"] and node["minutes"] == 40


def test_unmapped_resource_is_never_silently_safe():
    plan = {"resource_changes": [{"address": "aws_iam_role.x", "type": "aws_iam_role", "change": {"actions": ["update"]}}]}
    changes, unknown = engine.read_plan(plan)
    assert changes == [] and unknown == ["aws_iam_role.x"]
    assert engine.verdict(engine.assess([]), unknown) == "review"


def test_bad_plan_is_rejected():
    for bad in ({}, {"resource_changes": [{"address": "a"}]}):
        with pytest.raises((TypeError, ValueError)):
            engine.read_plan(json.loads(json.dumps(bad)))


def test_plan_respects_the_weeks_available():
    plan = engine.quarter_plan(10)
    assert sum(i["weeks"] for i in plan["chosen"]) + plan["unused_weeks"] == 10
    assert plan["deferred"]
    assert all(i["removed"] >= 0 for i in plan["chosen"] + plan["deferred"])
    assert engine.quarter_plan(0)["chosen"] == []

import pytest

from roadmap import engine
from roadmap.bad import BAD_PLANS
from roadmap.domain import SBY_ID, capacity


def test_capacity_applies_oncall_and_ramp():
    assert capacity(SBY_ID["steady-quarter"]) == 5.95
    assert capacity(SBY_ID["two-new-hires"]) == 5.1
    assert capacity(SBY_ID["incident-quarter"]) == 4.9


def test_plan_fits_and_orders_dependencies():
    p = engine.plan(SBY_ID["steady-quarter"])
    assert p["spent"] <= p["capacity"]
    assert p["order"].index("service-template") < p["order"].index("deploy-pipeline") if "deploy-pipeline" in p["order"] else True
    engine.check(SBY_ID["steady-quarter"], p["order"])


def test_one_team_item_is_left_not_staffed():
    rows = {r["id"]: r for r in engine.plan(SBY_ID["steady-quarter"])["rows"]}
    assert rows["report-export"]["outcome"] == "leave"
    assert rows["feature-flags"]["decision"] == "buy"


def test_govcloud_removes_gateway_and_holds_matrix():
    p = engine.plan(SBY_ID["govcloud-commitment"])
    assert "llm-gateway" not in p["order"]
    assert {r["id"]: r for r in p["rows"]}["llm-gateway"]["outcome"] == "off the roadmap"
    for x in p["order"]:
        assert p["matrix"][x]["saas"]["status"] == "ship"


def test_new_hires_shrink_the_plan():
    assert engine.plan(SBY_ID["two-new-hires"])["spent"] < engine.plan(SBY_ID["steady-quarter"])["spent"]


@pytest.mark.parametrize("bad", BAD_PLANS, ids=lambda b: b["id"])
def test_bad_plans_rejected(bad):
    with pytest.raises(engine.Rejected):
        engine.check(SBY_ID[bad["scenario"]], bad["picks"])

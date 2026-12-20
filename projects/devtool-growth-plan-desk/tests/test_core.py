from growth_plan.analysis import channel_table, describe, plan, scenario, verdicts
from growth_plan.data import generate


def table():
    return verdicts(channel_table(generate()))


def test_data_is_seeded():
    assert generate() == generate()
    assert len(generate()) == 42


def test_cheapest_channel_first_and_verdicts():
    t = table()
    assert t[0]["channel"] == "integration marketplace" and t[0]["verdict"] == "scale"
    by = {c["channel"]: c for c in t}
    assert by["paid search"]["verdict"] == "cut"
    assert by["paid social"]["won"] == 0 and by["paid social"]["verdict"] == "cut"
    assert by["webinars"]["verdict"] == "fix"


def test_plan_names_cut_and_scale_channels():
    text = " ".join(a for w in plan(table()) for a in w["actions"])
    assert "Pause paid search (cost per account $7,380)" in text and "Pause paid social (no accounts won)" in text and "Double the cadence on integration marketplace" in text
    assert [w["week"] for w in plan(table())] == [1, 2, 3, 4]


def test_scenario_bounds_and_zero():
    t = table()
    assert scenario(t, 0)["net"] == 0
    assert scenario(t, 500)["shift_pct"] == 100
    assert scenario(t, 100)["net"] > scenario(t, 50)["net"] > 0


def test_describe_lists_every_channel():
    assert describe(table()).count("verdict") == 7

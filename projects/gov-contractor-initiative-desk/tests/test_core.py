from initdesk import core, data

IDEAS = [dict(zip(data.FIELDS, row)) for row in data.SEED]


def by_key(out):
    return {r["key"]: r for r in out["ideas"]}


def test_controlled_data_outside_the_enclave_is_blocked_until_moved():
    before = by_key(core.evaluate(IDEAS, 500_000))
    assert before["proposal"]["decision"] == "Blocked"
    moved = [{**i, "moved": True} if i["key"] == "proposal" else i for i in IDEAS]
    after = by_key(core.evaluate(moved, 500_000))["proposal"]
    assert after["decision"] == "Fund now"
    assert after["spend"] == before["proposal"]["spend"] + core.MOVE_BUILD + core.MOVE_RUN


def test_a_missing_control_holds_an_idea_however_much_it_returns():
    got = by_key(core.evaluate(IDEAS, 500_000))["deliver"]
    assert got["decision"] == "Fix first"
    assert "audit log" in got["why"]


def test_funding_never_passes_the_budget():
    for budget in (0, 24_000, 60_000, 120_000):
        out = core.evaluate(IDEAS, budget)
        assert out["totals"]["spent"] <= budget
        assert out["totals"]["spent"] == sum(r["spend"] for r in out["ideas"] if r["decision"] == "Fund now")


def test_an_idea_that_costs_more_than_it_saves_is_not_funded():
    assert by_key(core.evaluate(IDEAS, 500_000))["search"]["decision"] == "Do not fund"


def test_measured_result_below_seventy_percent_stops_spending():
    for hours, word in ((63, "Expand"), (62, "Stop")):
        ideas = [{**i, "measured": hours} if i["key"] == "tickets" else i for i in IDEAS]
        out = core.evaluate(ideas, 500_000)
        assert by_key(out)["tickets"]["result"]["call"].startswith(word)
        assert "of promise" in out["brief"]

import pytest
from test_replay import LITERAL, cfg, history

from navcheck.feeds import load_history
from navcheck.gate import Answer, judge
from navcheck.plan import between, make_plan
from navcheck.replay import History
from navcheck.sample_data import sample

NAV_ONE_ERROR = "2026-11-05,Fund A,10.00,Accrual\n"


def test_tolerance_is_put_between_normal_days_and_the_error():
    # Differences: 3rd +5 bps, 4th -5 bps (approx), 5th +22 bps, known error. Halfway is about 13.5, nearest 5 is 15.
    h = history("2 10.000;3 10.005;4 10.000;5 10.022", "2 100;3 100;4 100;5 100", errors=NAV_ONE_ERROR)
    p = make_plan(h, cfg(), budget=2)
    assert [(s["path"], s["value"]) for s in p.steps] == [("tolerance_bps.by_asset_class.Bond", 15)]
    assert (p.steps[0]["before"]["missed"], p.steps[0]["after"]["missed"]) == (1, 0)
    assert p.steps[0]["after"]["false_alarms"] == 0


def test_no_tolerance_separates_and_the_budget_decides():
    # Normal days move +30 and -30 bps, the known error only 20: catching it costs two false alarms in 3 days.
    h = history("2 10.000;3 10.030;4 10.000;5 10.020", "2 100;3 100;4 100;5 100", errors=NAV_ONE_ERROR)
    tight = make_plan(h, cfg(), budget=2)
    assert tight.steps == []
    assert "20.0 bps" in tight.notes[0] and "30.0 bps" in tight.notes[0]
    loose = make_plan(h, cfg(), budget=100)
    assert loose.steps[0]["after"]["missed"] == 0 and loose.steps[0]["after"]["false_alarms"] == 2


def test_raising_a_tolerance_needs_a_known_error_to_measure_against():
    h = history("2 10;3 10.08;4 10.08", "2 100;3 100;4 100")
    p = make_plan(h, cfg(), budget=2)
    assert p.steps == [] and "no known error" in p.notes[0]


@pytest.mark.parametrize("low,high,want", [(6, 22, 15), (0, 9, 5), (11.2, 12.9, 12), (11.2, 11.4, 11.3), (50, 57, 55)])
def test_between_is_a_round_number_inside_the_gap(low, high, want):
    got = between(low, high)
    assert got == want and low <= got < high


@pytest.fixture(scope="module")
def client():
    s = sample()
    return History(load_history(**s["files"])), s


def base(client):
    from navcheck.draft import read_requirement
    return read_requirement(client[1]["requirement"], client[0].classes).config


def test_sample_story(client):
    h, _ = client
    before = h.replay(base(client)).counts
    assert (before["errors"], before["caught"], before["missed"], before["false_alarms"], before["passed_untested"]) \
        == (7, 4, 3, 6, 4)
    p = make_plan(h, base(client), budget=2)
    assert [(s["path"], s["value"]) for s in p.steps] == [
        ("when_input_missing", "not_tested"), ("distributions", "add_back"), ("unchanged_nav_days", 2),
        ("tolerance_bps.by_asset_class.Short-term bond", 15)]
    after = h.replay(p.config).counts
    assert (after["caught"], after["held"], after["missed"], after["false_alarms"], after["not_tested"]) == (6, 1, 0, 2, 4)
    assert any("Birch Small Companies" in n for n in p.notes)


def answers(config, baseline, reply="agreed"):
    from navcheck.gate import departures
    return {path: Answer(value=v, answer=reply) for path, v in departures(config, baseline).items()}


def test_gate_opens_only_when_the_client_has_agreed(client):
    h, b = client[0], base(client)
    assert judge(h, b, b, {}, 2).verdict == "not ready"
    c = make_plan(h, b, 2).config
    waiting = judge(h, c, b, {}, 2)
    assert waiting.verdict == "not ready" and len(waiting.questions) == 4
    assert all(q["status"] == "ask" for q in waiting.questions)
    assert judge(h, c, b, answers(c, b), 2).verdict == "ready"


def test_an_answer_counts_only_for_the_value_that_was_asked(client):
    h, b = client[0], base(client)
    c = make_plan(h, b, 2).config
    given = answers(c, b)
    moved = c.with_value("tolerance_bps.by_asset_class.Short-term bond", 12)
    g = judge(h, moved, b, given, 2)
    assert g.verdict == "not ready"
    assert [q["path"] for q in g.questions if q["status"] == "ask"] == ["tolerance_bps.by_asset_class.Short-term bond"]


def test_declined_change_becomes_a_known_gap(client):
    h, b = client[0], base(client)
    c = make_plan(h, b, 2).config
    given = answers(c, b)
    path = "tolerance_bps.by_asset_class.Short-term bond"
    given[path] = Answer(value=15, answer="declined")
    still_there = judge(h, c, b, given, 2)
    assert still_there.verdict == "not ready"
    back = c.with_value(path, None)
    g = judge(h, back, b, given, 2)
    assert g.verdict == "ready with known gaps"
    assert [r["fund"] for r in g.gaps] == ["Fir Short Duration"]
    assert path not in [s["path"] for s in make_plan(h, back, 2, declined={path}).steps]


def test_false_alarm_limit_blocks(client):
    h, b = client[0], base(client)
    c = make_plan(h, b, 2).config
    assert judge(h, c, b, answers(c, b), 1).verdict == "not ready"


def test_history_without_known_errors_proves_nothing():
    h = history("2 10;3 10", "2 100;3 100")
    g = judge(h, cfg(), cfg(), {}, 2)
    assert g.verdict == "not ready" and any("no known error" in x["text"].lower() for x in g.lines)


def test_literal_is_the_default():
    assert cfg().model_dump() == {"check": "nav_move_vs_benchmark", **LITERAL}

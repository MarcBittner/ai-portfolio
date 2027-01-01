import pytest

from stepcheck import log, reading
from stepcheck.report import report


@pytest.fixture(scope="module")
def steps(tmp_path_factory):
    return log.load(log.build(tmp_path_factory.mktemp("log") / "log.sqlite"))


def answers(result):
    return {s["id"]: s["answer"] for s in result["steps"]}


def test_seven_steps_at_three(steps):
    assert answers(report(steps, 3)) == {"channel": "rule", "approve": "redesign", "grade": "agent",
                                         "minimum": "redesign", "visit": "rule", "export": "leave", "split": "rule"}
    assert report(steps, 3)["headline"].startswith(
        "7 steps. 3 need only a rule, 1 is worth an AI agent, 2 should be redesigned, 1 is best left alone.")


def test_three_to_one_moves_the_channel_step_to_part_rule(steps):
    result = report(steps, 1, before=3)
    channel = next(s for s in result["steps"] if s["id"] == "channel")
    assert channel["answer"] == "rule_part"
    assert 0.5 < 1 - channel["to_person"] < 1
    assert "sales channel" in result["moved"] and "a person gets" in result["moved"]
    assert report(steps, 3)["hours"] > result["hours"]


def test_eight_adds_one_rule(steps):
    three, eight = answers(report(steps, 3)), answers(report(steps, 8))
    assert {k for k in three if three[k] != eight[k]} == {"minimum"} and eight["minimum"] == "rule"


def test_log_has_600_items_and_60_double_checks(steps):
    by_id = {s.id: s for s in steps}
    assert len(by_id["channel"].cases) == 600 and len(by_id["channel"].doubles) == 60
    assert len(by_id["export"].cases) == 36


def test_long_reasons_on_the_channel_step_do_not_make_it_agent_work(steps):
    channel = next(s for s in report(steps, 3)["steps"] if s["id"] == "channel")
    assert channel["reason_words"] >= 15 and channel["answer"] == "rule"


def test_the_recorded_reading_is_checked_against_text_and_log(steps):
    read = reading.load(steps)
    assert [s["activity"] for s in read["steps"]] == [s.id for s in steps]
    assert read["model"].startswith("Claude")
    bad = dict(read["steps"][0], sentence="Dana picks everything.")
    with pytest.raises(ValueError):
        reading.check([bad] + read["steps"][1:], steps)


def test_a_part_rule_names_what_goes_to_a_person(steps):
    channel = next(s for s in report(steps, 1)["steps"] if s["id"] == "channel")
    assert "Value over 5,000 dollars and category is vehicle: a person decides." in channel["lines"]


def test_the_two_items_shown_for_the_agent_step(steps):
    grade = next(s for s in report(steps, 3)["steps"] if s["id"] == "grade")
    first, second = grade["pair"]
    assert [first["note"], second["note"]] == ["Serviced in spring, everything works.", "Runs, but leaks when cold."]

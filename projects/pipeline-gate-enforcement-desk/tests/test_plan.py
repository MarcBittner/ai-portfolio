"""Who fixes what this week, and which gate can be required without stopping a team. Worked out by hand."""

import pytest

from gatedesk.errors import ReadError
from gatedesk.estate import read_estate
from gatedesk.plan import Change, pack, plan

TEAM = [{"who": "A", "knows": ["github", "azure"], "hours": 3}, {"who": "B", "knows": ["jenkins"], "hours": 2}]
TITLES = ("tests", "code", "vulnerability", "approval")


def gap(pipeline, *gates, system="github", hours=1, releases=1):
    return Change(pipeline, gates, system, hours, "edit", releases)


def people(team=TEAM):
    return read_estate("team: " + repr(team) + "\npipelines: {}").team


def test_work_goes_to_people_who_know_the_system():
    found = pack([gap("a", "tests", system="jenkins", hours=2), gap("b", "tests", system="azure", hours=3)], people())
    assert {g.pipeline: who for g, who in found.items()} == {"a": "B", "b": "A"}
    assert pack([gap("a", "tests", system="gitlab")], people()) is None
    assert pack([gap("a", "tests", system="jenkins", hours=1.5), gap("b", "tests", system="jenkins", hours=1)], people()) is None


def test_packing_moves_an_earlier_choice_when_it_has_to():
    """Both know GitHub, only X knows Azure. Taking X for the GitHub change first would leave Azure undone."""
    team = [{"who": "X", "knows": ["github", "azure"], "hours": 1}, {"who": "Y", "knows": ["github"], "hours": 1}]
    found = pack([gap("a", "tests", system="github"), gap("b", "tests", system="azure")], people(team))
    assert {g.pipeline: who for g, who in found.items()} == {"a": "Y", "b": "X"}


def test_a_gate_without_gaps_can_be_required_now():
    found = plan([], people(), {"a": 5})
    assert [g.decision for g in found.gates] == ["now"] * 4
    assert found.gates[0].refused == []


def test_the_gate_that_guards_more_releases_goes_first():
    """3 hours: tests needs 3 for 10 releases, code needs 2 for 4. Only one of them fits, and tests guards more."""
    gaps = [gap("a", "tests", hours=3, releases=10), gap("b", "code", hours=2, releases=4)]
    found = {g.gate: g for g in plan(gaps, people(), {"a": 10, "b": 4}).gates}
    assert (found["tests"].decision, found["code"].decision) == ("after", "not_yet")
    assert "Tests" in found["code"].reason
    assert found["code"].refused == ["b"] and found["code"].refused_releases == 4


def test_one_change_that_closes_two_gaps_is_paid_once():
    """Tests and code share the 2 h change of a. Together they take 2 + 1 = 3 h, not 5, so both fit into 3 h."""
    gaps = [gap("a", "tests", "code", hours=2, releases=5), gap("b", "code", hours=1, releases=1)]
    found = plan(gaps, people(), {"a": 5, "b": 1})
    assert [g.decision for g in found.gates] == ["after", "after", "now", "now"]
    assert [g.hours for g in found.gates] == [2, 3, 0, 0]
    assert len(found.work) == 2


def test_more_hours_change_the_advice_and_the_reason_says_how_many():
    gaps = [gap("a", "tests", system="jenkins", hours=3, releases=10)]
    found = plan(gaps, people(), {"a": 10}).gates[0]
    assert found.decision == "not_yet"
    assert "3 h of Jenkins" in found.reason and "2 h" in found.reason
    assert "1 h more for B" in found.reason
    team = [TEAM[0], {**TEAM[1], "hours": 3}]
    assert plan(gaps, people(team), {"a": 10}).gates[0].decision == "after"


def test_nobody_knows_the_system():
    found = plan([gap("a", "tests", system="gitlab")], people(), {"a": 1}).gates[0]
    assert "Nobody on the team knows GitLab CI" in found.reason


def test_spare_hours_go_to_the_most_releases_for_each_hour():
    """Code cannot be finished (4 + 1 + 1 h against 3). The spare 3 h take the two small ones, 9 and 8 releases an hour."""
    gaps = [gap("a", "code", hours=4, releases=12), gap("b", "code", releases=9), gap("c", "code", releases=8)]
    found = plan(gaps, people(), {"a": 12, "b": 9, "c": 8})
    assert [(g.pipeline, w) for g, w in found.work.items()] == [("b", "A"), ("c", "A")]
    assert found.gates[1].decision == "not_yet"


@pytest.mark.parametrize("text", [
    "", "team: 3", "pipelines: {a: {releases_a_week: -1}}", "team: [{who: A, knows: [svn], hours: 1}]\npipelines: {}",
    "team: [{who: A, knows: [azure], hours: .nan}]\npipelines: {}", "unknown: 1\npipelines: {}",
    "team: [{who: A, knows: [azure], hours: 1}, {who: A, knows: [azure], hours: 1}]\npipelines: {}",
])  # fmt: skip
def test_a_wrong_estate_file_is_refused_with_a_reason(text):
    with pytest.raises(ReadError):
        read_estate(text)

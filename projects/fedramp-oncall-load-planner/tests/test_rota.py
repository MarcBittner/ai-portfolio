from datetime import date

from oncallplan.model import Person
from oncallplan.rota import build

MONDAY = date(2026, 12, 28)


def person(name, cleared, **kw):
    return Person(name, -8.0, cleared, **kw)


def fed(week):
    return {week["slots"]["fedramp_primary"], week["slots"]["fedramp_secondary"]}


def test_only_cleared_engineers_hold_fedramp_slots():
    people = [person("A", True), person("B", True)] + [person(n, False) for n in "CD"]
    rota = build(people, MONDAY, 1)
    assert fed(rota["weeks"][0]) == {"A", "B"} and not rota["unfilled"]


def test_one_cleared_engineer_leaves_a_fedramp_slot_empty_rather_than_break_the_rule():
    people = [person("A", True)] + [person(n, False) for n in "BCD"]
    rota = build(people, MONDAY, 1)
    assert rota["unfilled"] == [{"week": "2026-12-28", "slot": "fedramp_secondary"}]
    assert rota["weeks"][0]["slots"]["fedramp_primary"] == "A"


def test_leave_overlapping_the_week_keeps_a_person_off():
    away = ((date(2027, 1, 1), date(2027, 1, 1)),)
    people = [person("A", True, leave=away), person("B", True), person("C", True), person("D", False),
              person("E", False)]
    assert "A" not in build(people, MONDAY, 1)["weeks"][0]["slots"].values()


def test_clearance_counts_from_its_date():
    people = [person("A", True), person("B", True, cleared_from=date(2027, 1, 4))]
    people += [person(n, False) for n in "CD"]
    rota = build(people, MONDAY, 2)
    assert [u["week"] for u in rota["unfilled"]] == ["2026-12-28"]
    assert fed(rota["weeks"][1]) == {"A", "B"}


def test_three_cleared_over_three_weeks_share_evenly_with_no_primary_back_to_back():
    people = [person(n, True) for n in "ABC"] + [person(n, False) for n in "DEFGH"]
    rota = build(people, MONDAY, 3)
    # Six FedRAMP shifts over three people is two each, and three primaries can all differ.
    assert [rota["fedramp_shifts"][n] for n in "ABC"] == [2, 2, 2]
    primaries = [w["slots"]["fedramp_primary"] for w in rota["weeks"]]
    assert sorted(primaries) == ["A", "B", "C"] and not rota["back_to_back"]


def test_two_cleared_are_both_on_every_week_and_swap_primary():
    people = [person("A", True), person("B", True)] + [person(n, False) for n in "CD"]
    rota = build(people, MONDAY, 3)
    assert [rota["fedramp_shifts"][n] for n in "AB"] == [3, 3]
    assert not rota["back_to_back"]  # they can swap primary and secondary each week


def test_nobody_holds_two_slots_in_one_week():
    people = [person(n, True) for n in "AB"]
    rota = build(people, MONDAY, 1)
    held = [n for n in rota["weeks"][0]["slots"].values() if n]
    assert len(held) == len(set(held)) == 2 and len(rota["unfilled"]) == 2

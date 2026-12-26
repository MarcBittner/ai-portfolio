"""Every expected number here was worked out by hand from the clock, not copied from the program."""
from datetime import date

import pytest

from nightcover.model import Event, Move, Person, Scenario, Settings
from nightcover.rules import Week, breaks

NORMAL = date(2027, 2, 8)  # Los Angeles is 8 hours behind London
CLOCK_CHANGE = date(2027, 3, 15)  # US clocks have moved, UK clocks have not: 7 hours
SWITCH_WEEK = date(2027, 3, 8)  # US clocks move on the Sunday of this week
ALL = [0, 1, 2, 3, 4, 5, 6]


def person(id, team="desk", city="Los Angeles", days=ALL, start="08:00", end="17:00", rate=40, movable=True):
    return Person(id=id, team=team, city=city, days=days, start=start, end=end, rate=rate, movable=movable)


def show(day=1, people=10000, name="Show", city="Los Angeles", doors="18:00", start="19:30", end="22:00"):
    return Event(day=day, name=name, site=name + " hall", city=city, doors=doors, start=start, end=end, people=people)


def scenario(people, events=(), week=NORMAL, **settings):
    base = {"overnight_staff": 400, "office_staff_la": 0, "office_staff_london": 0}
    return Scenario(week=week, people=list(people), events=list(events), incidents=[],
                    settings=Settings(**{**base, **settings}))


TWO_CITIES = [person("LA"), person("LN", city="London")]


def test_the_hole_is_seven_hours_a_night_in_a_normal_week():
    r = Week(scenario(TWO_CITIES)).evaluate([])
    assert [(g["role"], g["pt_from"], g["pt_to"], g["hours"]) for g in r["gaps"]] == [
        ("desk", "17:00", "00:00", 7.0)] * 7
    assert r["at_risk"] == 7 * 7 * 400


def test_the_hole_grows_to_eight_hours_when_only_the_us_clocks_have_moved():
    r = Week(scenario(TWO_CITIES, week=CLOCK_CHANGE)).evaluate([])
    assert {(g["pt_from"], g["pt_to"], g["hours"]) for g in r["gaps"]} == {("17:00", "01:00", 8.0)}
    assert r["at_risk"] == 7 * 8 * 400


def test_the_week_in_which_the_clocks_move_has_one_long_night():
    r = Week(scenario(TWO_CITIES, week=SWITCH_WEEK)).evaluate([])
    assert [g["hours"] for g in sorted(r["gaps"], key=lambda g: g["day"])] == [7.0] * 6 + [8.0]


def test_an_event_needs_three_roles_from_two_hours_before_doors_to_one_hour_after_the_end():
    # Window 16:00 to 23:00. Desk is there until 17:00. No network engineer, no lead.
    r = Week(scenario(TWO_CITIES, [show()])).evaluate([])
    tue = {(g["role"], g["pt_from"], g["pt_to"]): g["people_hours"] for g in r["gaps"] if g["day"] == 1}
    assert tue == {
        ("desk", "17:00", "00:00"): 6 * 10400 + 1 * 400,
        ("network", "16:00", "23:00"): 7 * 10000,
        ("lead", "16:00", "23:00"): 7 * 10000,
    }
    assert r["events"][0]["covered"] is False


def test_one_engineer_for_two_shows_stands_at_the_bigger_one():
    shows = [show(people=3000, name="Club"), show(people=17000, name="Arena")]
    team = [person("N", "network", start="15:00", end="00:00")]
    r = Week(scenario(team, shows)).evaluate([])
    gaps = [g for g in r["gaps"] if g["role"] == "network"]
    assert [(g["events"], g["people_hours"]) for g in gaps] == [(["Club"], 7 * 3000)]


def test_a_london_engineer_does_not_count_as_hands_in_los_angeles():
    team = [person("N", "network", city="London", start="22:00", end="08:00")]  # 14:00 to 00:00 Pacific
    r = Week(scenario(team, [show(day=1)])).evaluate([])
    assert [g["hours"] for g in r["gaps"] if g["role"] == "network"] == [7.0]


def test_a_london_lead_does_count_for_los_angeles():
    team = [person("L", "lead", city="London", start="22:00", end="08:00")]
    r = Week(scenario(team, [show(day=1)])).evaluate([])
    assert [g for g in r["gaps"] if g["role"] == "lead"] == []


def test_a_lead_on_call_counts_and_a_desk_move_is_priced():
    team = [person("LA"), person("LN", city="London"), person("L", "lead", rate=100)]
    w = Week(scenario(team, [show()], call_fee=180, evening_premium=25))
    r = w.evaluate([Move(person="LA", day=1, shift="late"), Move(person="L", day=1, shift="on_call")])
    assert [g for g in r["gaps"] if g["role"] == "lead" and g["day"] == 1] == []
    # 16:00 to 01:00 has 7 hours after 18:00: 7 x 40 x 25% = 70. The call fee is 180.
    assert r["cost"] == 70 + 180


def test_an_extra_shift_is_paid_at_the_overtime_rate():
    w = Week(scenario([person("LA", days=[0])], overtime_rate=150))
    assert w.evaluate([Move(person="LA", day=2, shift="late")])["cost"] == 9 * 40 * 1.5


def test_the_second_desk_seat_exists_only_in_office_hours():
    # Office hours 08:00 to 17:00 on five weekdays, half of 2000 people wait for the second seat.
    r = Week(scenario(TWO_CITIES, office_staff_la=2000)).evaluate([])
    second = [g for g in r["gaps"] if g["role"] == "second desk"]
    # London is still there until 09:00 Pacific, so the seat is empty from 09:00.
    assert [(g["pt_from"], g["hours"], g["people_hours"]) for g in second] == [("09:00", 8.0, 8000)] * 5


def test_a_handover_without_overlap_is_found():
    # LA ends 00:00, London starts 08:00 London = 00:00 Pacific. Nobody sees both sides.
    team = [person("LA", start="08:00", end="00:00"), person("LN", city="London")]
    r = Week(scenario(team)).evaluate([])
    assert [h["pt"] for h in r["cold_handovers"]] == ["00:00"] * 7
    assert r["at_risk"] == 7 * 0.5 * 400


def test_a_late_shift_forbids_the_next_morning():
    w = Week(scenario([person("LA")]))
    assert breaks(w, [Move(person="LA", day=1, shift="late")]) == [
        "LA has 7 hours of rest between the shifts of Tuesday and Wednesday, the rule is 11."]
    ok = [Move(person="LA", day=1, shift="late"), Move(person="LA", day=2, shift="noon")]
    assert breaks(w, ok) == []


def test_the_next_monday_counts_for_the_rest_rule():
    w = Week(scenario([person("LA")]))
    assert breaks(w, [Move(person="LA", day=6, shift="late")])


def test_too_many_late_nights_and_two_extra_shifts_are_refused():
    w = Week(scenario([person("LA", days=[0, 1, 2])], max_late_nights=2))
    late = [Move(person="LA", day=d, shift="late") for d in (0, 1, 2)]
    assert breaks(w, late) == ["LA has 3 late nights, the rule is 2."]
    extra = [Move(person="LA", day=d, shift="noon") for d in (4, 5)]
    assert breaks(w, extra) == ["LA has 2 extra shifts, the rule is 1."]


@pytest.mark.parametrize("shift", ["on_call", "early"])
def test_a_shift_that_this_person_cannot_work_is_refused(shift):
    w = Week(scenario([person("LA")]))
    assert "cannot work" in breaks(w, [Move(person="LA", day=1, shift=shift)])[0]


def test_an_event_that_ends_after_midnight():
    r = Week(scenario([person("N", "network", start="15:00", end="00:00")],
                      [show(doors="21:00", start="22:00", end="01:30")])).evaluate([])
    assert [(g["pt_from"], g["pt_to"]) for g in r["gaps"] if g["role"] == "network"] == [("00:00", "02:30")]

from test_rules import TWO_CITIES, person, scenario, show

from nightcover.model import Incident, Move
from nightcover.replay import replay


def fault(**kw):
    base = {"title": "Scanners offline", "day": 1, "time": "18:30", "city": "Los Angeles", "needs": ["desk"],
            "minutes": 40}
    return Incident(**{**base, **kw})


def run(people, incidents, moves=(), events=()):
    s = scenario(people, events)
    s.incidents = incidents
    return replay(s, list(moves))


def test_a_call_in_the_hole_waits_for_london():
    r = run(TWO_CITIES, [fault()], events=[show()])["rows"][0]
    assert r["wait"] == 330  # 18:30 to 00:00
    assert r["fixed_pt"] == "00:40"
    assert r["before_end"] is False


def test_the_same_call_is_answered_at_once_with_a_late_shift():
    r = run(TWO_CITIES, [fault()], [Move(person="LA", day=1, shift="late")], [show()])["rows"][0]
    assert (r["wait"], r["fixed_pt"], r["before_end"]) == (0, "19:10", True)


def test_work_stops_at_the_end_of_the_shift_and_starts_again_with_the_next_one():
    r = run(TWO_CITIES, [fault(time="16:30", minutes=60)])["rows"][0]
    assert (r["wait"], r["dropped"], r["fixed_pt"]) == (0, 420, "00:30")


def test_everyone_needed_must_be_there():
    team = [*TWO_CITIES, person("N", "network", start="20:00", end="23:00")]
    r = run(team, [fault(time="16:00", needs=["desk", "network"], minutes=30)])["rows"][0]
    # The desk leaves at 17:00 and the engineer comes at 20:00: they meet only the next day, never at once.
    assert r["wait"] is None and r["fixed_pt"] is None


def test_a_lead_on_call_needs_half_an_hour():
    team = [person("D", start="08:00", end="02:00"), person("L", "lead")]
    r = run(team, [fault(needs=["desk", "lead"])], [Move(person="L", day=1, shift="on_call")])["rows"][0]
    assert (r["wait"], r["fixed_pt"]) == (30, "19:40")

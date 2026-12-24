from askdesk.advice import SEARCH_TASKS, apply_moves, coverage, evaluate, options
from askdesk.engine import run
from askdesk.model import Scenario
from helpers import item, person, plan, ships

Q, L = "qualified", "learning"
A, B = person("a", Identity=Q), person("b", Identity=Q)


def urgent(**over):
    """x takes 60 h. Alone: a works days 0-9, b approves 9 h on days 10-11, ships day 12, Wed 27 Jan.
    With r (12 h) on top: b has 12 h on days 0-1, 4 h on day 2, the other 44 h by day 10; a approves on
    days 11-12; ships day 13, Thu 28 Jan. One day late."""
    r = item("r", "2027-02-01", ("Identity", 12), fixed=True, state="asked")
    x = item("x", "2027-01-27", ("Identity", 60), fixed=over.pop("x_fixed", True))
    return plan([A, B], [r, x], **over)


def test_saying_yes_names_the_date_it_breaks():
    e = evaluate(urgent(), [])
    assert ships(e["before"]) == {"x": "2027-01-27"}
    assert ships(e["asked"]) == {"r": "2027-01-14", "x": "2027-01-28"}
    assert e["verdict"]["tone"] == "no" and e["verdict"]["breaks"] == ["x"]


def test_free_hours_in_the_department_are_not_free_hours_in_the_discipline():
    p = urgent()
    idle = person("w", Workplace=Q)
    p = plan([A, B, idle], [i.model_dump(mode="json") for i in p.items])
    sheet = evaluate(p, [])["sheet"]
    # 15 days from 11 to 29 Jan plus Mon 1 Feb = 16 days, 96 h each. a and b carry 69 h of x.
    assert sheet["free"] == 96 * 3 - 69 and sheet["needed"] == 14
    assert sheet["disciplines"] == [{"discipline": "Identity", "needed": 14, "free": 96 * 2 - 69, "people": 2}]


def test_the_cheapest_way_to_keep_every_date_is_found():
    # r behind x: b works days 0-1, a is busy to day 9 and approves on day 10, ships day 11, Tue 26 Jan.
    best = options(urgent())["options"][0]
    assert [m["kind"] for m in best["moves"]] == ["place"]
    assert best["summary"]["fixed_missed"] == 0 and best["summary"]["broken"] == 0
    p = urgent()
    after = run(p, apply_moves(p, Scenario.of(p), best["moves"]))
    assert ships(after) == {"x": "2027-01-27", "r": "2027-01-26"}


def test_an_earlier_date_for_the_request_changes_the_advice():
    # r must now ship on the 14th, so it has to stay on top, and x can only be paused if it is not fixed.
    p = urgent(x_fixed=False)
    p.items[0].due = p.items[0].due.replace(month=1, day=14)
    best = options(p)["options"]
    assert best[0]["summary"]["fixed_missed"] == 0
    assert all(o["summary"]["fixed_missed"] == 0 or o["moves"] for o in best)
    assert not any(m["kind"] == "pause" and m["item"] == "r" for o in best for m in o["moves"])


def test_a_fixed_commitment_is_never_offered_for_pausing():
    out = options(urgent())
    assert not any(m["kind"] == "pause" for o in out["options"] + out["rejected"] for m in o["moves"])


def test_partner_over_the_budget_is_not_offered_and_the_reason_is_given():
    # One qualified person: blocked. A partner writes it (12 h, 1980 dollars) and a approves it.
    base = {"people": [A], "items": [item("r", "2027-02-01", ("Identity", 12), fixed=True, state="asked")]}
    ok = options(plan(**base, partner_budget=1980))
    assert ok["options"][0]["moves"][0]["kind"] == "partner"
    poor = options(plan(**base, partner_budget=1979))
    assert poor["options"] == []
    assert any("1,980" in r["reason"] and "1,979" in r["reason"] for r in poor["rejected"])


def test_coverage_names_what_breaks_when_one_person_is_away():
    p = plan([A, B, person("w", Workplace=Q)], [item("x", "2027-01-14", ("Identity", 12), fixed=True)])
    c = coverage(p)
    by = {row["id"]: row for row in c["people"]}
    assert by["a"]["breaks"] == ["x"] and by["w"]["breaks"] == []
    counts = {d["discipline"]: d["qualified"] for d in c["disciplines"]}
    assert counts["Identity"] == 2 and counts["Workplace"] == 1


def test_a_plan_without_a_request_is_repaired_the_same_way():
    # a out for two weeks: b writes x (Mon, Tue), nobody can approve until Mon 25. c is learning: 6 h of
    # coaching needs a mentor, b, on Mon; b writes Tue and Wed; c approves Thu; ships Fri 15.
    a = person("a", out=["2027-01-11", "2027-01-18"], Identity=Q)
    p = plan([a, B, person("c", Identity=L)], [item("x", "2027-01-15", ("Identity", 12), fixed=True)],
             coaching_hours=6, partner_budget=0)
    assert evaluate(p, [])["verdict"]["tone"] == "no"
    best = options(p)["options"][0]
    assert best["moves"] == [{"kind": "coach", "discipline": "Identity", "mentor": "b", "learner": "c"}]
    assert best["summary"]["fixed_missed"] == 0


def test_the_search_stays_inside_its_limit_on_the_largest_plan():
    team = [person(f"p{n}", Identity=Q, Data=Q if n % 2 else L) for n in range(25)]
    work = [item(f"w{n}-", "2027-01-20", ("Identity", 60), ("Data", 60), ("Data", 60)) for n in range(40)]
    out = options(plan(team, work))
    assert out["tried"] <= SEARCH_TASKS // 120 and out["options"]


def test_a_request_that_ends_after_the_plan_is_not_called_on_time():
    e = evaluate(plan([A, B], [item("r", "2028-01-01", ("Identity", 400), state="asked")]), [])
    assert e["verdict"]["tone"] == "no" and "on time" not in e["verdict"]["headline"]
    assert "after this 12 week plan" in e["verdict"]["headline"]


def test_a_date_that_was_late_already_is_not_blamed_on_the_request():
    # x was promised for the 26th and ships on the 27th without r. With r it ships on the 28th.
    p = urgent()
    p.items[1].due = p.items[1].due.replace(day=26)
    headline = evaluate(p, [])["verdict"]["headline"]
    assert "breaks" not in headline and "1 date that was late already gets later" in headline


def test_dates_that_fail_without_the_request_are_not_hidden():
    # Only w is qualified in Workplace, so y never ships, with or without r.
    p = plan([A, B, person("w", Workplace=Q)],
             [item("y", "2027-01-29", ("Workplace", 6)), item("r", "2027-01-29", ("Identity", 6), state="asked")])
    headline = evaluate(p, [])["verdict"]["headline"]
    assert headline == ("Yes. It ships on time and no other date moves. "
                        "1 other promised date fails with or without it.")

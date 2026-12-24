"""The rule that decides where a person stays in control, against cases worked out by hand."""
import pytest

from signoff.line import (
    LIMIT,
    Line,
    Money,
    Row,
    clean_needed,
    effects,
    money,
    repair,
    split,
    trim,
    upper_bound,
    verdict,
)


def row(name, stops="", wrong=False, minutes=10, value=1000, period="Q"):
    return Row(id=name, period=period, minutes=minutes, value=value, wrong=wrong, stops=frozenset(stops.split()))


ROWS = [
    row("clean"),
    row("price-real", "price", wrong=True, minutes=30),
    row("price-needless", "price", minutes=20),
    row("new", "first", minutes=12),
    row("both", "price terms", wrong=True, minutes=40),
    row("big", minutes=15, value=50_000),
]


def line(checks, limit=None):
    return Line(frozenset(checks.split()), limit)


def test_an_order_is_booked_alone_only_when_no_active_check_stops_it():
    alone, stopped = split(ROWS, line("price first terms", 20_000))
    assert [r.id for r in alone] == ["clean"]
    assert len(stopped) == 5
    alone, _ = split(ROWS, line("price"))
    assert [r.id for r in alone] == ["clean", "new", "big"]


def test_the_limit_stops_orders_above_it_and_not_at_it():
    assert len(split([row("at", value=100)], line("", 100))[0]) == 1
    assert len(split([row("over", value=100.01)], line("", 100))[0]) == 0


def test_a_check_is_judged_only_by_what_rests_on_it_alone():
    e = {x["id"]: x for x in effects(ROWS, line("price first terms", 20_000), ["price", "first", "terms"])}
    # "both" is still stopped by terms, so only price-real gets through without price
    assert (e["price"]["wrong"], e["price"]["needless"], e["price"]["minutes"]) == (1, 1, 20)
    assert (e["terms"]["wrong"], e["terms"]["needless"]) == (0, 0)
    assert (e["first"]["wrong"], e["first"]["needless"], e["first"]["minutes"]) == (0, 1, 12)
    assert (e[LIMIT]["wrong"], e[LIMIT]["minutes"]) == (0, 15)
    assert e["price"]["wrong_value"] == 1000


def test_a_check_that_is_off_shows_what_it_would_stop():
    e = {x["id"]: x for x in effects(ROWS, line("terms"), ["price", "first", "terms"])}
    assert e["price"]["on"] is False
    assert (e["price"]["wrong"], e["price"]["needless"]) == (1, 1)


def test_trimming_drops_what_caught_nothing_and_never_two_checks_that_cover_each_other():
    rows = [row("x", "a b", wrong=True), row("y", "a"), row("z", "b", minutes=30)]
    left = trim(rows, line("a b"), ["a", "b"], set())
    assert left.on == frozenset("a")  # b costs more, so it goes; then a is the only one left that stops x
    assert not [r for r in split(rows, left)[0] if r.wrong]


def test_trimming_keeps_controls_and_checks_that_cost_nothing():
    left = trim(ROWS, line("price first terms idle", 20_000), ["price", "first", "terms", "idle"], {"first"})
    assert left.on == frozenset({"price", "first", "terms", "idle"})
    assert left.limit is None


def test_repair_takes_the_check_that_catches_most_and_costs_least():
    rows = [row("bad", "first twin", wrong=True), row("n1", "first"), row("n2", "first"), row("n3", "twin")]
    fix = repair(rows, line(""), ["first", "twin", "price"])
    assert (fix["id"], fix["catches"], fix["needless"]) == ("twin", 1, 1)
    assert repair([row("bad", "", wrong=True)], line(""), ["first"]) is None


def test_upper_bound_matches_the_exact_binomial():
    # no error in n: 1 - 0.05 ** (1/n)
    assert upper_bound(0, 59) == pytest.approx(0.0495, abs=1e-4)
    assert upper_bound(0, 0) == 1
    assert upper_bound(3, 3) == 1
    # published one-sided 95% Clopper-Pearson limit for 1 in 10
    assert upper_bound(1, 10) == pytest.approx(0.3942, abs=1e-4)


def test_clean_bookings_needed():
    assert clean_needed(0.02) == 149
    assert clean_needed(0.05) == 59
    assert clean_needed(0.05, 1) == 93


def test_money_by_hand():
    # 4 orders, two booked alone (30 minutes together), one of them wrong. 400 orders a quarter: factor 100.
    rows = [row("a", minutes=10), row("b", minutes=20, wrong=True), row("c", "price"), row("d", "price")]
    m = money(rows, line("price"), Money(orders=400, rate=60, running=1000, build=5000, confirm=5, audit=10, repair=30))
    # desk today 50 min * 100 / 60; saved 30 * 100 = 3000 min; audit 200 * 10% * 5 = 100 min; repair 100 * 30 = 3000 min
    assert m["baseline_hours"] == pytest.approx(83.33, abs=0.01)
    assert m["gross_hours"] == pytest.approx(50)
    assert m["audit_hours"] == pytest.approx(100 / 60)
    assert m["repair_hours"] == pytest.approx(50)
    assert m["net_hours"] == pytest.approx(-100 / 60)
    assert m["net_quarter"] == pytest.approx(-100 - 1000)
    assert m["payback_months"] is None


def verdict_for(rows, on="price", proof=False, last=False, **terms):
    return verdict(rows, line(on), Money(**terms), proof=proof, tuned=not proof, last=last)


def test_the_verdict_refuses_wrong_bookings_and_does_not_take_tuning_orders_as_proof():
    assert verdict_for([row("bad", wrong=True), *[row(str(i)) for i in range(30)]])["kind"] == "stop"
    clean = [row(str(i), minutes=20) for i in range(60)]
    assert verdict_for(clean)["kind"] == "untested"
    v = verdict_for(clean, proof=True)
    assert v["kind"] == "confirm" and v["still_needed"] == 149 - 60
    assert verdict_for([row(str(i), minutes=20) for i in range(149)], proof=True)["kind"] == "go"


def test_the_verdict_says_when_a_safe_agent_is_not_worth_running():
    clean = [row(str(i), minutes=1) for i in range(149)]
    assert verdict_for(clean, proof=True, orders=100, running=9000)["kind"] == "not-worth"
    assert verdict_for([row("a", "price")], proof=True)["kind"] == "nothing"

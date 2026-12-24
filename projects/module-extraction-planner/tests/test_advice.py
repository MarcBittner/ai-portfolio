from helpers import PAY, PLAN, parsed, plan

from extraction.advice import Choices, advise
from extraction.errors import InputError


def verdict(module="billing", text=PLAN, choices=None, log=None):
    r = advise(log or parsed(PAY), plan(text), choices or Choices())
    return next(m for m in r.modules if m.name == module), r


def test_cut_next_when_it_fits_and_pays_back():
    # 10 days lost = 2 weeks a quarter, less 0.5 to run it: 6 in a year against 2 of work.
    m, r = verdict()
    assert (m.verdict, m.weeks, m.saves_per_quarter, m.first_year) == ("next", 2, 1.5, 4)
    assert m.fit.finish == 4 and m.fit.slips == {"Portal": 1}
    assert r.next == "billing"


def test_fixing_the_date_flips_the_advice():
    m, r = verdict(choices=Choices(fixed={"Portal": True}))
    assert m.verdict == "no_room" and "Portal" in m.reason and r.next is None


def test_an_unsafe_shortcut_is_refused_even_when_it_fits():
    m, _ = verdict(choices=Choices(designs={"payments#create": "retry"}))
    assert m.fit.fits and m.verdict == "unsafe" and "policies" in m.reason


def test_leave_it_in_when_a_year_does_not_pay_for_it():
    # 5 days = 1 week a quarter less 0.5 is 2 a year against 2 of work: not more than it costs.
    m, _ = verdict(text=PLAN.replace("days: 10", "days: 5"))
    assert m.verdict == "leave" and m.first_year == 0


def test_a_gap_stops_the_advice_until_it_is_closed():
    text = PLAN.replace("tables: [payments, ledger], jobs: []", "tables: [payments, ledger], jobs: [MonthEndJob]")
    m, _r = verdict(text=text)
    assert m.verdict == "gap" and "MonthEndJob" in m.reason


def test_naming_an_owner_through_a_choice():
    text = PLAN.replace("policies, terms", "terms")
    assert verdict(text=text)[0].verdict == "gap"
    assert verdict(text=text, choices=Choices(owners={"policies": "policies"}))[0].verdict == "next"


def test_choices_that_name_nothing_are_refused():
    for c in (Choices(owners={"policies": "nope"}), Choices(fixed={"nope": True}), Choices(designs={"x": "magic"})):
        try:
            verdict(choices=c)
        except InputError:
            continue
        raise AssertionError(c)


def test_no_room_names_both_ways_it_fails():
    m, _ = verdict(choices=Choices(fixed={"Portal": True}))
    assert m.reason == ("To finish inside 4 weeks, it pushes Portal 1 week past its fixed date. "
                        "Behind the fixed dates, it ends in week 6.")

"""Each expected week was worked out on paper. Week 1 is 4 to 8 January 2027; a package finishes on a Friday."""
from datetime import date

import pytest
from helpers import eng, job, pkg, plan

from benchdesk import schedule


def weeks(p):
    s = schedule.run(p)
    return {g["id"]: g["finish_week"] for g in s["engagements"]}


def status(p, id):
    return next(g for g in schedule.run(p)["engagements"] if g["id"] == id)


def test_second_engagement_costs_a_switch_in_the_week_they_share():
    # a: 30 + 20 h, leaves 10 h in week 2, less 4 h to switch = 6 h on b. b still needs 14 h: week 3.
    p = plan([eng("Ann")], [job("a", [pkg("x", 50, "Ann")]), job("b", [pkg("y", 20, "Ann")], due="2027-04-02")])
    assert weeks(p) == {"a": 2, "b": 3}
    # a: 30 + 10 h, leaves 20 - 4 = 16 h on b. 4 h left: week 3. Without the switch b would end in week 2.
    p = plan([eng("Ann")], [job("a", [pkg("x", 40, "Ann")]), job("b", [pkg("y", 20, "Ann")], due="2027-04-02")])
    assert weeks(p) == {"a": 2, "b": 3}
    p.rules.switch_hours = 0
    assert weeks(p) == {"a": 2, "b": 2}


def test_no_more_than_the_allowed_number_of_engagements_in_a_week():
    jobs = [job(n, [pkg("x", 5, "Ann")], due=f"2027-04-0{i + 1}") for i, n in enumerate("abcd")]
    # 5 + (4+5) + (4+5) = 23 h of 30: room for hours, but the fourth engagement waits a week.
    assert weeks(plan([eng("Ann")], jobs)) == {"a": 1, "b": 1, "c": 1, "d": 2}


def test_a_learner_takes_half_as_long_again():
    a = plan([eng("Ann")], [job("a", [pkg("x", 30, "Ann")])])
    b = plan([eng("Bo", lead="", learning="rating")], [job("a", [pkg("x", 30, "Bo")])])
    assert (weeks(a)["a"], weeks(b)["a"]) == (1, 2)


def test_successor_starts_the_week_after_and_leave_pushes_it():
    p = plan([eng("Ann"), eng("Bo", out=[2, 3])],
             [job("a", [pkg("x", 10, "Ann"), pkg("y", 10, "Bo", after=["x"])])])
    assert weeks(p) == {"a": 4}


def test_time_zone_overlap_blocks_customer_facing_work():
    assert schedule.overlap(1, -6) == 1  # 8 h day less 7 h apart
    assert schedule.overlap(-3, -6) == 5
    assert schedule.overlap(12, -10) == 6  # 22 h apart is 2 h apart across the date line
    assert schedule.overlap(5.5, -6) == 0
    p = plan([eng("Far", tz=1)], [job("a", [pkg("x", 10, "Far", customer_facing=True)])])
    s = status(p, "a")
    assert s["finish_week"] is None and "1 h" in s["blocked"][0]
    p.committed[0].packages[0].customer_facing = False
    assert weeks(p) == {"a": 1}


def test_renewal_date_is_met_or_slips_a_whole_month():
    # 1 April less 45 days' notice less 14 days' testing is 1 February. Friday 29 January is week 4.
    def carrier(hours):
        return plan([eng("Ann")], [job("a", [pkg("x", hours, "Ann")], date_type="renewal", notice_days=45,
                                       miss_cost=50_000)])
    ok = status(carrier(120), "a")
    assert (ok["ready_by"], ok["finish"], ok["windows_late"]) == (date(2027, 2, 1), date(2027, 1, 29), 0)
    late = status(carrier(121), "a")
    # One hour more is Friday 5 February. The next date is 1 May, whose ready-by is 3 March.
    assert (late["finish"], late["windows_late"], late["lands_on"]) == (date(2027, 2, 5), 1, date(2027, 5, 1))
    assert late["cost"] == 50_000


def test_month_end_dates_do_not_drift():
    assert schedule.add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert schedule.add_months(date(2027, 1, 31), 2) == date(2027, 3, 31)
    assert schedule.add_months(date(2027, 11, 1), 3) == date(2028, 2, 1)


def test_internal_target_costs_by_the_week_and_a_fixed_date_once():
    p = plan([eng("Ann")], [job("t", [pkg("x", 90, "Ann")], due="2027-01-08", date_type="target", miss_cost=1000)])
    assert (status(p, "t")["windows_late"], status(p, "t")["cost"]) == (2, 2000)
    p = plan([eng("Ann")], [job("f", [pkg("x", 90, "Ann")], due="2027-01-08", miss_cost=1000)])
    assert (status(p, "f")["windows_late"], status(p, "f")["cost"]) == (2, 1000)


@pytest.mark.parametrize("place,expected", [("date", {"a": 2, "b": 1}), ("paused", {"a": 1, "b": 2})])
def test_paused_work_goes_behind_everything_else(place, expected):
    p = plan([eng("Ann")], [job("a", [pkg("x", 30, "Ann")], due="2027-04-02"),
                            job("b", [pkg("y", 30, "Ann")], due="2027-02-01", place=place)])
    assert weeks(p) == expected


def test_late_work_names_who_and_what_it_waited_for():
    p = plan([eng("Ann")], [job("a", [pkg("x", 60, "Ann")], due="2027-01-10", place="front"),
                            job("b", [pkg("y", 30, "Ann")], due="2027-01-08")])
    why = status(p, "b")["why"]
    assert "Ann" in why and "60 h" in why and "A" in why

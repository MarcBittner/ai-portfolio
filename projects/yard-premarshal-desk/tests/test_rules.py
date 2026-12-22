from datetime import datetime

from yarddesk import rules, seed


def at(hour):
    return datetime(2026, 12, 22, hour)


def test_published_check_digit_example():
    assert seed.check_digit("CSQU305438") == 3


def test_dig_out_never_buries_an_earlier_pickup():
    yard = {(1, 1): ["T", "X"], (1, 2): ["EARLY"], (8, 4): []}
    due = {"T": at(7), "EARLY": at(6)}
    job = rules.plan_job(yard, due, "T")
    assert [m["to_stack"] for m in job["moves"]] == [(8, 4)]
    assert rules.morning_rehandles(yard, due) == 1
    rules.apply(yard, job["moves"])
    assert rules.morning_rehandles(yard, due) == 0


def test_box_leaving_first_is_not_a_job():
    assert rules.plan_job({(1, 1): ["T", "FIRST"]}, {"T": at(8), "FIRST": at(6)}, "T") is None


def test_no_safe_slot():
    yard = {(1, 1): ["T", "X"], (1, 2): ["EARLY"]}
    assert rules.plan_job(yard, {"T": at(7), "EARLY": at(6)}, "T") == {"moves": None}

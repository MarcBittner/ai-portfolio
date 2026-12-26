from datetime import date

from recheck.plan import make_plan
from recheck.score import tally

MON = date(2026, 12, 28)


def row(i, due):
    return {"id": i, "due": due}


def test_most_urgent_first_and_the_smallest_pace_that_holds():
    rows = [row("a", "2027-02-01"), row("b", "2026-12-29"), row("c", "2026-12-28"), row("d", "2026-12-29")]
    plan = make_plan(rows, MON, per_day=1, prep_days=0)
    assert [(s["id"], s["day"], s["late"]) for s in plan["slots"]] == [
        ("c", "2026-12-28", False), ("b", "2026-12-29", False), ("d", "2026-12-30", True), ("a", "2026-12-31", False)]
    # Three calls are due by the 29th, two working days: two a day.
    assert plan["needed"] == 2
    assert not any(s["late"] for s in make_plan(rows, MON, 2, 0)["slots"])


def test_weekend_is_skipped():
    plan = make_plan([row("a", "2027-02-01")], date(2027, 1, 2), 4, 0)
    assert plan["slots"][0]["day"] == "2027-01-04"


def test_preparation_time_moves_the_last_safe_day():
    slot = make_plan([row("a", "2027-01-10")], MON, 4, 7)["slots"][0]
    assert slot["last_safe"] == "2027-01-03"


def test_tally_by_hand():
    labels = {"1": "callback", "2": "lawyer", "3": "callback", "4": "declined", "5": "declined", "6": "declined"}
    verdicts = {"1": "callback", "2": "ask", "3": "declined", "4": "ask", "5": "declined", "6": "declined"}
    got = tally(labels, verdicts)
    assert (got["wrong"], got["found"], got["missed"], got["reviewed"], got["needless"]) == (3, 2, ["3"], 3, ["4"])
    assert got["random"] == 1.5  # 3 calls read at random out of 6, half of which are wrong

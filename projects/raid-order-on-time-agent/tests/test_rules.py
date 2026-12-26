"""Every expected value here was worked out by hand from sample.py and a calendar."""
import copy

import pytest

from raidontime.rules import BadPull, assess
from raidontime.sample import ORDERS, PRIVATE, TITAN, _keys, _raids

SAMPLE = {o["id"]: o for o in ORDERS}


def order(id, **changes):
    return copy.deepcopy(SAMPLE[id]) | changes


@pytest.mark.parametrize("id,raw,count,target,status,finish", [
    ("A-1042", 5, 2, 3, "on_time", "2026-12-21T21:30:00Z"),
    ("A-1038", 3, 2, 3, "late", "2026-12-22T20:10:00Z"),
    ("W-2214", 4, 4, 8, "late", None),
    ("A-1051", 1, 1, 4, "cannot_confirm", None),
    ("A-1040", 2, 1, 2, "late", None),
    ("W-2210", 6, 5, 8, "on_time", "2026-12-20T21:00:00Z"),
    ("C-3307", 10, 8, 10, "on_time", "2026-12-20T19:30:00Z"),
    ("A-1047", 2, 2, 4, "on_time", "2026-12-21T19:50:00Z"),
    ("A-1029", 1, 1, 1, "done", None),
    ("W-2198", 1, 1, 1, "done", None),
])
def test_sample_order(id, raw, count, target, status, finish):
    f = assess(order(id))
    assert (f["raw"], f["count"], f["target"], f["status"], f["finish"]) == (raw, count, target, status, finish)


def test_every_row_says_why_it_does_not_count():
    reasons = [r["reason"] for r in assess(order("A-1042"))["rows"]]
    assert reasons == ["Played before the order was placed", "", "Another raid: King's Fall",
                       "Joined at a checkpoint, not from the start", "", "Not completed"]


def test_second_clear_in_one_week_has_no_loot():
    assert "already had its loot clear" in assess(order("A-1038"))["rows"][2]["reason"]


def test_loot_lock_used_before_the_order_was_placed_still_blocks_the_week():
    # The Wednesday clear is before the new order date, yet it used up the week of 15 Dec.
    f = assess(order("A-1038", placed="2026-12-17T00:00:00Z"))
    assert f["count"] == 0
    assert "already had its loot clear" in f["rows"][2]["reason"]


def test_second_character_opens_a_second_loot_clear_this_week():
    o = order("A-1038")
    o["characters"].append(TITAN)
    f = assess(o)
    assert (f["status"], f["finish"]) == ("on_time", "2026-12-21T19:10:00Z")


def test_week_turns_over_at_the_reset_and_not_at_midnight():
    o = order("A-1038", target=2, placed="2026-12-15T00:00:00Z", pulls=[{"at": "2026-12-20T17:50:00Z", "body": _raids(
        (SAMPLE["A-1038"]["characters"][0], 1374392663, "2026-12-15T16:59:00Z", 60, True, True),
        (SAMPLE["A-1038"]["characters"][0], 1374392663, "2026-12-15T17:00:00Z", 60, True, True))}])
    assert assess(o)["status"] == "done"


def test_late_order_that_more_hours_would_save():
    # 4 keys left, 90 booked minutes hold two of 40, so two more are missing. The 10 spare minutes help,
    # so 70 more booked minutes are enough and the page must not ask for "at least 80".
    f = assess(order("W-2214"))
    assert f["remedy"] == "Book time for 2 more runs of 40 minutes each before Tue 22 Dec 15:00 UTC."
    assert f["fit"] == 2
    saved = order("W-2214", sessions=[["2026-12-20T20:00:00Z", "2026-12-20T22:40:00Z"]])
    assert (assess(saved)["status"], assess(saved)["finish"]) == ("on_time", "2026-12-20T22:40:00Z")


def test_late_order_that_no_hours_can_save():
    remedy = assess(order("A-1038"))["remedy"]
    assert "No extra hours help" in remedy
    assert "Tue 22 Dec 18:10 UTC" in remedy  # reset 17:00 plus one 70 minute run


def test_a_run_after_the_promised_time_does_not_fit_before_it():
    f = assess(order("A-1038", target=4))  # its only planned run is Tue 19:00, and Tue 12:00 was promised
    assert len(f["runs"]) == 1 and f["fit"] == 0


def test_booking_advice_names_the_reset_when_the_loot_is_used():
    remedy = assess(order("A-1038", promised="2026-12-23T12:00:00Z", sessions=[]))["remedy"]
    assert remedy == ("Book time for 1 more run of 70 minutes before Wed 23 Dec 12:00 UTC. "
                      "The loot opens again Tue 22 Dec 17:00 UTC.")


def test_a_finish_in_another_year_says_the_year():
    assert "2030" in assess(order("A-1038", target=200))["remedy"]


def test_vault_keys_from_last_week_are_gone():
    o = order("W-2214", pulls=[{"at": "2026-12-20T17:50:00Z", "body": _keys(
        ("The Dawnbreaker", 10, "2026-12-15T14:59:00Z", True), ("Halls of Atonement", 10, "2026-12-16T18:00:00Z", True))}],
        placed="2026-12-14T00:00:00Z")
    assert [r["reason"] for r in assess(o)["rows"]] == ["Before this week's reset, so the vault no longer has it", ""]


def test_key_over_time_does_not_count_when_the_order_says_in_time():
    o = order("W-2198", pulls=[{"at": "2026-12-20T17:50:00Z", "body": _keys(
        ("Halls of Atonement", 12, "2026-12-19T18:36:00Z", False))}])
    assert assess(o)["rows"][0]["reason"] == "Over time, and the order asks for in time"


def test_private_history_then_recovery():
    before = assess(order("A-1051"))
    assert before["pull"]["error"] == "private"
    assert before["ceiling"] == 3  # one seen, plus two 60 minute runs that fit Friday's two hours
    o = order("A-1051")
    o["pulls"].append({"at": o["now"], "body": o["opened"]})
    after = assess(o)
    assert (after["count"], after["status"], after["finish"]) == (3, "on_time", "2026-12-21T21:00:00Z")


def test_private_history_with_nothing_played_since_changes_nothing():
    o = order("A-1047")
    o["pulls"].append({"at": o["now"], "body": PRIVATE})
    assert assess(o)["status"] == "on_time"


def test_private_history_but_late_even_in_the_best_case():
    o = order("A-1051", target=9)
    assert assess(o)["status"] == "late"


def test_order_never_pulled_is_not_called_late():
    o = order("A-1051")
    o["pulls"] = o["pulls"][1:]
    f = assess(o)
    assert (f["count"], f["status"]) == (0, "cannot_confirm")


def test_same_run_listed_twice_counts_once():
    o = order("A-1029", target=2)
    rows = next(iter(o["pulls"][0]["body"]["characters"].values()))["Response"]["activities"]
    rows.append(copy.deepcopy(rows[0]))
    f = assess(o)
    assert f["count"] == 1 and f["rows"][1]["reason"] == "The same run, listed twice"


def test_missing_report_leaves_the_question_open():
    o = order("A-1029")
    o["pulls"][0]["body"]["reports"] = {}
    f = assess(o)
    assert (f["count"], f["status"]) == (0, "cannot_confirm")
    assert "No run report" in f["rows"][0]["reason"]


def test_a_plain_activity_history_reply_is_read_as_the_ordered_character():
    o = order("A-1029")
    o["pulls"][0]["body"] = next(iter(o["pulls"][0]["body"]["characters"].values()))
    assert assess(o)["rows"][0]["who"] == "Hunter"


@pytest.mark.parametrize("id,body", [
    ("A-1042", {}), ("A-1042", []), ("A-1042", {"characters": 3}), ("A-1042", {"Response": {"activities": [7]}}),
    ("A-1042", {"Response": {"activities": [{"period": "yesterday"}]}}), ("W-2210", {"current_period": {}}),
    ("W-2210", {"current_period": {"best_runs": [{"keystone_level": "x"}]}}), ("C-3307", {"log": "all done"}),
    ("W-2210", {"current_period": {"best_runs": [{"keystone_level": 10, "completed_timestamp": 1e30}]}}),
])
def test_bad_pull_is_named_and_not_guessed(id, body):
    with pytest.raises(BadPull):
        assess(order(id, pulls=[{"at": SAMPLE[id]["now"], "body": body}]))


def test_promise_already_broken_names_the_earliest_finish():
    f = assess(order("A-1042", promised="2026-12-19T00:00:00Z"))
    assert f["remedy"] == "The promised time has passed. The earliest finish is Sun 20 Dec 19:30 UTC."

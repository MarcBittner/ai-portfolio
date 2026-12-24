"""Cases worked out by hand: who owns each read after a mainboard has moved."""
from identityrollout.records import Event, Rule, resolve, valid_imei

A, B, C, D = "001010000000016", "001010000000024", "001010000000032", "001010000000040"
LIVE = Rule(False, False, False)
FULL = Rule(True, True, True)


def ev(n, kind, imei, read="electronic", old=None, partner="P", day=None, result="", amount=0.0):
    return Event(str(n), f"2026-11-{day or n:02d}T09:00", partner, kind, imei, read, old, result, amount)


def groups(events, rule):
    got = resolve(events, rule)
    return {e.id: got.record.get(e.id) for e in events}


def test_the_test_imeis_are_valid_and_one_wrong_digit_is_not():
    assert all(valid_imei(x) for x in (A, B, C, D))
    assert valid_imei("490154203237518")  # the worked example in the numbering standard
    assert not valid_imei("490154203237517")
    assert not valid_imei("49015420323751")


SWAP = [
    ev(1, "test", A, result="pass"),
    ev(2, "repair", B, old=A),
    ev(3, "test", B, result="pass"),
    ev(4, "credit", A, "label"),
]


def test_live_rule_splits_a_phone_after_a_board_swap():
    assert groups(SWAP, LIVE) == {"1": "R-1", "2": "R-1", "3": "R-3", "4": "R-1"}


def test_full_rule_keeps_one_record_through_the_swap():
    assert set(groups(SWAP, FULL).values()) == {"R-1"}


def test_following_repairs_without_reading_labels_moves_the_split_to_the_label():
    assert groups(SWAP, Rule(True, False, False)) == {"1": "R-1", "2": "R-1", "3": "R-1", "4": "R-4"}


DONOR = [
    ev(1, "credit", A, amount=90),
    ev(2, "scrap", A),
    ev(3, "intake", B),
    ev(4, "repair", A, old=B),  # A's board goes into B's housing
    ev(5, "test", A, result="pass"),
    ev(6, "intake", A, "label"),  # the sticker still names the dismantled housing
]


def test_live_rule_merges_the_donor_and_the_phone_that_got_its_board():
    assert groups(DONOR, LIVE) == {"1": "R-1", "2": "R-1", "3": "R-3", "4": "R-3", "5": "R-1", "6": "R-1"}


def test_full_rule_gives_the_board_to_the_new_housing_and_the_label_to_the_old_one():
    assert groups(DONOR, FULL) == {"1": "R-1", "2": "R-1", "3": "R-3", "4": "R-3", "5": "R-3", "6": "R-1"}


def test_wrong_check_digit_is_held_for_a_person_only_when_the_rule_says_so():
    bad = A[:-1] + "9"
    events = [ev(1, "intake", A), ev(2, "certificate", bad)]
    assert groups(events, LIVE)["2"] == "R-2"
    got = resolve(events, FULL)
    assert "2" not in got.record and "check digit" in got.held["2"]


def test_removed_board_that_turns_up_without_a_repair_is_held():
    events = [ev(1, "intake", A), ev(2, "repair", B, old=A), ev(3, "test", A), ev(4, "intake", A, "typed")]
    got = resolve(events, FULL)
    assert "no repair says where" in got.held["3"]
    assert "4" in got.held  # typed: nobody can tell whether the sticker or the board was read
    assert groups(events, Rule(True, False, False))["3"] == "R-3"  # without the label rule it cannot tell


def test_repair_that_could_mean_two_housings_is_held():
    # B's housing got board A. A second repair takes board A out: from B's housing, or is it A's own late paper?
    events = [ev(1, "intake", A), ev(2, "intake", B), ev(3, "repair", A, old=B), ev(4, "repair", C, old=A)]
    got = resolve(events, FULL)
    assert "two housings" in got.held["4"]


def test_scrapped_donor_leaves_no_doubt_about_the_next_repair():
    events = [ev(1, "scrap", A), ev(2, "intake", B), ev(3, "repair", A, old=B), ev(4, "repair", C, old=A)]
    assert resolve(events, FULL).record["4"] == "R-2"


def test_contradictions_do_not_depend_on_trusting_the_rule():
    assert set(resolve(SWAP, LIVE).contradictions) == {"3"}  # B was named by a repair, yet opened a record
    assert set(resolve(SWAP, Rule(True, False, False)).contradictions) == {"4"}
    assert set(resolve(SWAP, FULL).contradictions) == set()
    assert "5" in resolve(DONOR, LIVE).contradictions  # tested again after it was dismantled
    assert set(resolve(DONOR, FULL).contradictions) == {"6"}  # the sticker of a dismantled phone came back


def test_events_are_replayed_by_time_not_by_file_order():
    assert groups(list(reversed(SWAP)), FULL) == groups(SWAP, FULL)

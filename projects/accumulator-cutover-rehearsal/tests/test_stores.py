"""Both services and the reference, against balances worked out by hand. Limits: 1,500 deductible and 6,000 out of
pocket for a person, twice that for a family."""
import pytest

from cutover.stores import Event, New, Old, Truth

M, W = "F001-1", "F001-2"


def ev(claim, ded, oop=None, version=1, was=(0, 0), member=M, year=2026, t=0, kind="claim"):
    return Event(t, kind, claim, version, member, year, ded * 100, (ded if oop is None else oop) * 100, was[0] * 100, was[1] * 100)


def left(store, member=M):
    d, o = store.left(member)
    return d / 100, o / 100


def feed(events, key="version"):
    old, new, truth = Old(), New(key), Truth()
    for e in events:
        for s in (old, new, truth):
            s.apply(e)
    return old, new, truth


def test_plain_claims_agree_everywhere():
    old, new, truth = feed([ev("A", 400), ev("B", 100, 300)])
    assert left(old) == left(new) == left(truth) == (1000, 5300)


def test_the_family_limit_can_be_the_smaller_one():
    # 1,500 + 1,200 of 3,000 for the family leaves 300, although the second person alone would have 300 and a third 1,500
    events = [ev("A", 1500), ev("B", 1200, member=W)]
    for s in feed(events):
        assert left(s, M)[0] == 0 and left(s, W)[0] == 300 and left(s, "F001-3")[0] == 300


def test_a_correction_replaces_the_claim_and_a_reversal_takes_it_out():
    events = [ev("A", 400), ev("A", 250, version=2, was=(400, 400)), ev("B", 100), ev("B", 0, version=2, was=(100, 100))]
    for s in feed(events):
        assert left(s) == (1250, 5750)


def test_the_old_service_forgets_what_lies_above_the_limit():
    # 1,000 + 800 = 1,800, stored as 1,500. Taking 800 back leaves 700 in the old row, 1,000 in truth.
    old, new, truth = feed([ev("A", 1000), ev("B", 800), ev("B", 0, version=2, was=(800, 800))])
    assert left(old)[0] == 800
    assert left(new)[0] == left(truth)[0] == 500
    assert old.faults["F001"] == {"limit"}


def test_the_old_service_counts_a_file_that_is_sent_twice():
    old, new, truth = feed([ev("P", 50, kind="pharmacy"), ev("P", 50, kind="pharmacy")])
    assert left(old)[0] == 1400 and left(new)[0] == left(truth)[0] == 1450
    assert old.faults["F001"] == {"resent"}


def test_the_old_service_counts_a_claim_from_last_year():
    old, new, truth = feed([ev("L", 200, year=2025)])
    assert left(old)[0] == 1300 and left(new)[0] == left(truth)[0] == 1500


def test_what_the_new_service_makes_of_each_way_to_recognise_a_claim():
    twice = [ev("A", 400), ev("A", 400)]
    corrected = [ev("A", 400), ev("A", 250, version=2, was=(400, 400))]
    assert left(feed(twice, "none")[1])[0] == 700
    assert left(feed(corrected, "none")[1])[0] == 1250
    assert left(feed(twice, "number")[1])[0] == 1100
    assert left(feed(corrected, "number")[1])[0] == 1100  # the correction is taken for a repeat
    assert left(feed(corrected, "version")[1])[0] == 1250


def test_an_older_version_that_arrives_late_changes_nothing():
    late = [ev("A", 250, version=2, was=(400, 400)), ev("A", 400)]
    _, new, truth = feed(late)
    assert left(new) == left(truth) == (1250, 5750)


def test_a_batch_that_fails_leaves_nothing_behind():
    new = New("none")
    with pytest.raises(RuntimeError):
        new.batch([ev("A", 400), ev("B", 100)], fail_after=1)
    assert left(new)[0] == 1500
    new.batch([ev("A", 400), ev("B", 100)])
    assert left(new)[0] == 1000


def test_the_old_row_is_the_fixed_width_text_the_service_really_keeps():
    old, _, _ = feed([ev("A", 400, 450), ev("B", 20, member=W)])
    assert old.row("F001") == "1:00040000:00045000|2:00002000:00002000"

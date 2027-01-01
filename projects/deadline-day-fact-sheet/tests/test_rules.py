"""The traps, written before the rules: which claim does choose.sql believe?"""
import pytest

from factsheet.check import decide

NOW = "2027-02-04T14:00"


def claim(cid, value, source, question="q", as_of="2027-02-04T09:00", **kw):
    return {"id": cid, "value": value, "source": source, "question": question, "as_of": as_of, **kw}


def run(claims, owner="own", max_age=36, asks="q"):
    return decide(claims, asks=asks, owner=owner, max_age_hours=max_age, now=NOW)


def test_copy_of_a_copy_counts_once_and_never_outvotes_the_owner():
    got = run([claim("a", 18, "own"), claim("b", 19, "site"),
               claim("c", 19, "notes", copy_of="b"), claim("d", 19, "mail", copy_of="c")])
    assert got.value == 18 and got.verdicts["d"] == "copy"


def test_correction_that_arrives_before_its_original():
    got = run([claim("new", 41, "own", as_of="2027-02-04T08:00", replaces="old", entered="2027-02-03T01:00"),
               claim("old", 42, "own", as_of="2027-02-03T22:00", entered="2027-02-04T10:00")])
    assert got.value == 41 and got.verdicts["old"] == "replaced"


def test_copy_of_a_replaced_entry_is_dropped():
    got = run([claim("old", 42, "own"), claim("new", 41, "own", replaces="old"),
               claim("c", 42, "notes", copy_of="old")])
    assert got.value == 41 and got.verdicts["c"] == "copy_of_replaced"


def test_correction_of_a_correction():
    got = run([claim("a", 1, "own"), claim("b", 2, "own", replaces="a"), claim("c", 3, "own", replaces="b")])
    assert got.value == 3


def test_two_sources_right_about_different_questions():
    got = run([claim("a", 31.4, "own"), claim("b", 32.1, "cam", question="other")])
    assert got.value == 31.4 and got.verdicts["b"] == "other_question"


def test_owner_too_old_leaves_it_open_even_if_another_is_newer():
    got = run([claim("a", 1, "own", as_of="2027-01-01T09:00"), claim("b", 2, "site")])
    assert got.value is None and got.verdicts["a"] == "too_old"


def test_owner_missing_leaves_it_open_whatever_the_majority_says():
    got = run([claim("a", 5, "site"), claim("b", 5, "notes"), claim("c", 5, "mail")])
    assert got.value is None


def test_three_equal_from_one_origin_leaves_it_open():
    got = run([claim("a", 5, "site"), claim("b", 5, "notes", copy_of="a"), claim("c", 5, "mail", copy_of="a")])
    assert got.value is None and got.verdicts["b"] == got.verdicts["c"] == "copy"


def test_two_owner_entries_that_differ_are_open_not_newest_wins():
    got = run([claim("a", 1, "own", as_of="2027-02-04T08:00"), claim("b", 2, "own", as_of="2027-02-04T10:00")])
    assert got.value is None


@pytest.mark.parametrize("truthless", [True])
def test_rules_never_see_the_true_value(truthless):
    from factsheet import check

    assert all("truth" not in c for case in check.cases(seed=1) for c in case["claims"])


def test_sixty_disagreements_are_reported_as_they_come_out():
    from factsheet import check

    got = check.disagreements()
    for part in ("build", "final"):
        for way in ("rules", "newest", "order"):
            assert sum(got[part][way].values()) == 30
    assert got["players"] == 20
    assert got["build"] != got["final"] or got["build"]["rules"]

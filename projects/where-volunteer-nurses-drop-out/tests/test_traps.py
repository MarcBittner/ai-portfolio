"""Every hard case against the answer written down before the count existed."""
import csv

import pytest
from conftest import DATA, SETS

from nursedrop import count, load

TRAPS = ["twin-a", "twin-b", "rename", "namesake-a", "namesake-b", "two-states", "uk-nl", "month-first",
         "van-der", "again", "clerk", "after-giving-up", "sailing-day"]


def answers(name):
    with open(DATA / name / "answers.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.mark.parametrize("name", SETS)
@pytest.mark.parametrize("trap", TRAPS)
def test_trap_is_one_person_at_the_right_step(name, trap):
    season = count.count(load.season(DATA / name))
    rows = [a for a in answers(name) if a["Person"] == f"trap-{trap}"]
    ids = {a["ApplicationId"] for a in rows}
    found = [p for p in season.people if ids & set(p.apps)]
    assert len(found) == 1, "one person, not two"
    assert set(found[0].apps) == ids, "nobody else joined to her"
    truth = next(a for a in rows if a["Counted"] == "1")
    assert (found[0].step, found[0].outcome) == (int(truth["Step"]), truth["Outcome"])


@pytest.mark.parametrize("name", SETS)
def test_unknown_words_and_a_non_nurse_are_listed_not_counted(name):
    season = count.count(load.season(DATA / name))
    assert sorted(x.reason for x in season.left_out) == [
        "not a nurse", "unknown status", "unknown status", "unknown status"]
    counted = {a for p in season.people for a in p.apps}
    assert not counted & {x.app for x in season.left_out}


@pytest.mark.parametrize("name", SETS)
def test_dutch_word_covers_license_and_references(name):
    season = count.count(load.season(DATA / name))
    nl = [r for r in season.records if r.office == "NL" and r.ends[2]]
    assert nl and all(r.ends[3] == r.ends[2] for r in nl)


@pytest.mark.parametrize("name", SETS)
def test_confirmed_pairs_are_joined_and_doubtful_ones_wait(name):
    season = count.count(load.season(DATA / name))
    confirmed = [p for p in season.pairs if p.kind == "confirmed"]
    assert len(confirmed) == 2 and all(p.by and p.on for p in confirmed)
    waiting = [p for p in season.pairs if p.kind == "waits"]
    assert waiting
    for pair in waiting:
        assert not any({pair.a, pair.b} <= set(p.contacts) for p in season.people)


@pytest.mark.parametrize("name", SETS)
def test_every_step_adds_up(name):
    season = count.count(load.season(DATA / name))
    for change in ["nothing", "check-first", "one-form", "weeks-first"]:
        for step in season.picture(change):
            assert step["went_on"] + step["gave_up"] + step["waiting"] + step["silent"] == step["came"]

import pytest

from notepin import trial
from notepin.network import sample
from notepin.reader import read
from notepin.shapes import Settings


def rows(target=5, limit=60, own=None):
    cases = [(n, read(sample(), n["text"])) for n in trial.notes("trial_notes")]
    out = trial.compare(sample(), cases, Settings(), own, target, limit)
    return out | {"rows": {r["key"]: r for r in out["rows"]}}


def wrong(row):
    return {r["id"]: r["asset"] for r in row["results"] if r["result"] == "wrong"}


def test_the_bound_is_the_one_in_the_textbook():
    # No mistake in 59 tries: 0.95 ** 59 = 0.0485, the first below 0.05.
    assert trial.clean_needed(0.05) == 59
    assert trial.most_wrong(59) < 0.05 < trial.most_wrong(58)


def test_the_rule_in_use_sets_no_wrong_pin_but_is_not_proven():
    now = rows()["rows"]["now"]
    assert now["wrong"] == 0 and now["verdict"] == "Keep, with a person checking each pin"


def test_words_over_phone_puts_the_two_left_for_right_slips_on_the_wrong_bank():
    row = rows()["rows"]["words"]
    assert wrong(row) == {37: "C-13", 38: "C-12"} and row["verdict"] == "Hold"
    assert row["asked"] < rows()["rows"]["now"]["asked"]


def test_a_tight_distance_picks_the_neighbour():
    # Said 380 m, so 342 to 418 m. Along the river C-16 is 403 m away and C-15 is 463 m, 45 m too far.
    row = rows()["rows"]["tight"]
    assert wrong(row) == {39: "C-16"} and row["verdict"] == "Hold"


def test_without_the_runner_up_check_a_near_miss_is_lost():
    # Said 350 m, so 262 to 438 m. C-16 at 403 m fits, C-15 at 463 m misses by 25 m and is the one meant.
    row = rows()["rows"]["runner"]
    assert wrong(row) == {40: "C-16"} and row["verdict"] == "Hold"


def test_a_change_that_saves_no_question_is_no_gain():
    own = rows(own=Settings(distance_pct=26))["rows"]["own"]
    assert own["wrong"] == 0 and own["verdict"] == "No gain"


def test_the_limits_change_the_advice():
    assert rows(target=20)["rows"]["now"]["verdict"] == "Keep"
    held = rows(limit=30)["rows"]["now"]
    assert held["verdict"] == "Hold" and "Your limit is 30%" in held["reason"]


def test_own_settings_are_run_too():
    assert wrong(rows(own=Settings(distance_pct=10, words_first=True))["rows"]["own"]).keys() == {39}


@pytest.mark.parametrize("name", ["sample_notes", "trial_notes"])
def test_each_note_means_an_asset_on_the_map(name):
    assert all(n["meant"] in sample().ids for n in trial.notes(name))

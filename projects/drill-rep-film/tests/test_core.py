import pytest

from drill_rep_film.core import DRILLS, Rejected, check_reps, summarize


def rep(t, points, *missed):
    return {"t": t, "points": points, "missed": list(missed)}


def test_summary_scores_the_set_and_names_the_most_missed_checkpoint():
    reps = [rep(1, 3), rep(2, 2, "early"), rep(3, 0, "early", "feet"), rep(4, 3)]
    s = summarize(DRILLS["serve-receive"], reps, previous_pct=50)
    assert (s["pct"], s["average"], s["best_streak"], s["clean"], s["change"]) == (67, 2.0, 2, 2, 17)
    assert (s["focus"]["id"], s["focus"]["count"], s["met_goal"]) == ("early", 2, False)


def test_clean_set_has_no_focus():
    assert summarize(DRILLS["form-shooting"], [rep(1, 1)])["focus"] is None


@pytest.mark.parametrize("reps", [
    [],
    [rep(11, 3)],
    [rep(2, 3), rep(2.1, 3)],
    [rep(3, 3), rep(2, 3)],
    [rep(1, 7)],
    [rep(1, 3, "elbow")],
])
def test_bad_reps_are_refused(reps):
    with pytest.raises(Rejected):
        check_reps("serve-receive", 10, reps)

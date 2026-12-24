"""The gate, against numbers worked out by hand."""
import math

import numpy as np
import pytest

from repairdesk import rules
from repairdesk.rules import Score, decide, judge


def score(repair, right, n, home_loss=0.0, classes=None, rising=False):
    return Score(repair=repair, right=right, n=n, home_loss=home_loss, classes=classes or {}, rising=rising)


def gate(scores, floor=0.8, rounds=1, max_rounds=4):
    alpha = 0.05 / (6 * max_rounds)
    judged = [judge(s, floor, 0.02, alpha) for s in scores]
    return decide(judged, floor, alpha, rounds, max_rounds, per_round=120)


def test_a_perfect_run_still_has_a_lower_bound():
    # All n right: the exact bound is alpha ** (1 / n). 0.05 ** (1/59) = 0.9505
    low, high = rules.bounds(59, 59, 0.05)
    assert low == pytest.approx(0.9505, abs=1e-4) and high == 1
    low, high = rules.bounds(0, 59, 0.05)
    assert low == 0 and high == pytest.approx(1 - 0.9505, abs=1e-4)
    assert rules.bounds(0, 0, 0.05) == (0, 1)


def test_textbook_interval():
    # 8 of 10 at 2.5% a side is the published exact interval 0.444 to 0.975
    assert rules.bounds(8, 10, 0.025) == pytest.approx((0.444, 0.975), abs=1e-3)


def test_class_mix_is_recovered_without_labels():
    # Even training mix; 80% of answers say (.9, .1), 20% say (.1, .9).
    # Best mix q solves .1 + .8 q = .8, so q = .875
    p = np.array([[0.9, 0.1]] * 80 + [[0.1, 0.9]] * 20)
    mix, new = rules.reweight(p, np.array([0.5, 0.5]))
    assert mix[0] == pytest.approx(0.875, abs=1e-3)
    # .9 * .875 / (.9 * .875 + .1 * .125) = .984
    assert new[0, 0] == pytest.approx(0.984, abs=1e-3)


def test_drift_index_by_hand():
    # (.9-.5) ln(.9/.5) + (.1-.5) ln(.1/.5) = .2351 + .6438
    assert rules.psi_shares([0.5, 0.5], [0.9, 0.1]) == pytest.approx(0.8789, abs=1e-4)
    assert rules.psi_shares([0.5, 0.5], [1.0, 0.0]) < math.inf


def test_statuses():
    a = 0.05 / 24
    assert judge(score("leave", 118, 120), 0.8, 0.02, a).status == "pass"
    assert judge(score("leave", 60, 120), 0.8, 0.02, a).status == "fail"
    assert judge(score("leave", 100, 120), 0.8, 0.02, a).status == "unproven"
    assert judge(score("tune", 118, 120, home_loss=0.05), 0.8, 0.02, a).status == "blocked"
    assert judge(score("tune", 118, 120, home_loss=0.02), 0.8, 0.02, a).status == "pass"


def test_a_good_total_cannot_hide_a_lost_class():
    # At 1% a side, 1 of 9 could still be a class found 54% of the time; 0 of 12 is at most 1 - .01 ** (1/12) = 32%
    a = 0.05 / 24
    ok = judge(score("leave", 112, 120, classes={"cargo": (1, 9)}), 0.8, 0.02, a)
    lost = judge(score("leave", 112, 120, classes={"cargo": (0, 12)}), 0.8, 0.02, a)
    assert ok.status == "pass"
    assert lost.status == "blocked" and "cargo" in lost.why


def test_the_smallest_repair_that_passes_wins():
    d = gate([score("leave", 70, 120), score("feed", 114, 120), score("retrain", 119, 120)])
    assert (d.action, d.repair) == ("ship", "feed")
    d = gate([score("leave", 114, 120), score("feed", 120, 120)])
    assert (d.action, d.repair) == ("ship", "leave")


def test_more_labels_only_when_they_could_change_the_answer():
    assert gate([score("leave", 60, 120), score("feed", 106, 120)]).action == "label"
    # 80% right can never prove 80%: more labels would be wasted
    assert gate([score("leave", 60, 120), score("feed", 96, 120)]).action == "pull"
    # nothing left in the label plan
    assert gate([score("leave", 200, 480), score("feed", 400, 480)], rounds=4).action == "pull"


def test_a_retrained_model_that_is_still_learning_gets_more_labels():
    assert gate([score("leave", 40, 120), score("retrain", 70, 120, rising=True)]).action == "label"
    assert gate([score("leave", 40, 120), score("retrain", 70, 120, rising=False)]).action == "pull"
    assert gate([score("leave", 40, 120), score("tune", 70, 120, home_loss=0.3, rising=True)]).action == "pull"


def test_labels_needed():
    # All right at alpha .05 and a floor of .8: .8 ** n <= .05 first at n = 14
    assert rules.labels_needed(1.0, 0.8, 0.05, 1000) == 14
    assert rules.labels_needed(0.8, 0.8, 0.05, 1000) is None


def test_watch_rule():
    assert rules.watch(110, 120, 0.8) == "held"
    assert rules.watch(80, 120, 0.8) == "broken"
    assert rules.watch(97, 120, 0.8) == "unclear"


def test_taking_the_model_off_does_not_claim_more_than_was_tested():
    # 98 of 120 is 81.7%, above the floor: it is unproven, not proven bad, and 480 labels would not settle it
    d = gate([score("leave", 60, 120), score("feed", 98, 120)])
    assert d.action == "pull" and "is proven to reach the floor" in d.why and "of this label plan" in d.why
    assert "would not change" not in gate([score("feed", 400, 480)], rounds=4).why


def test_the_advice_names_the_cause_it_points_to():
    assert "input changed" in gate([score("leave", 60, 120), score("feed", 114, 120)]).why
    assert "class mix changed" in gate([score("leave", 60, 120), score("mix", 114, 120)]).why

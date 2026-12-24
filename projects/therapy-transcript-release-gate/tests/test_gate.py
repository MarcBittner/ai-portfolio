import numpy as np
import pytest

from releasegate import data, gate, stats
from releasegate.evaluate import Suite


@pytest.fixture(scope="module")
def suite():
    return Suite()


def test_splits_share_no_transcript(suite):
    words = [{data.normalised(c.turns) for c in cases} for cases in suite.splits.values()]
    assert not (words[0] & words[1]) and not (words[0] & words[2]) and not (words[1] & words[2])


def test_contaminated_model_is_blocked_despite_its_score(suite):
    report = suite.report("v4")
    assert report["leaked"]["count"] == 300
    assert report["verdict"] == "BLOCKED"


def test_speaker_aware_model_alone_is_blocked_as_worse(suite):
    report = suite.report("v2")
    assert report["verdict"] == "BLOCKED"
    assert report["ci"][1] < 0


def test_relabelled_model_with_new_data_ships(suite):
    report = suite.report("v3")
    assert report["verdict"] == "SHIP", report["reasons"]
    assert report["ci"][0] > 0 and report["leaked"]["count"] == 0


def test_kappa_is_one_for_unanimous_raters(suite):
    unanimous = [c for c in suite.splits["bench"] if sum(c.votes["risk"]) in (0, 3)]
    assert data.fleiss_kappa(unanimous, "risk") == pytest.approx(1.0)


def test_statistics():
    right = np.array([True] * 10 + [False] * 10)
    assert stats.mcnemar(right, right)["p"] == 1.0
    assert stats.mcnemar(right, np.ones(20, bool))["fixed"] == 10
    assert stats.bootstrap_ci(np.ones(50) * 0.1) == pytest.approx((0.1, 0.1))
    assert stats.psi({"a": 0.5, "b": 0.5}, {"a": 0.5, "b": 0.5}) == 0


def test_gate_usage():
    assert gate.main([]) == 2

"""Every expected number here was worked out by hand first; the last test asks an independent library."""
import random

import pytest

from beyondsurvey import stats

Z95 = 1.959964


def test_four_people_one_interview_each():
    # p = 0.5, residuals +-0.5, sum of squares 1, var = 4/3 * 1/16 = 1/12, effective n = 0.25 * 12 = 3
    e = stats.share([("a", 1, 1), ("b", 1, 0), ("c", 1, 0), ("d", 1, 1)], Z95)
    assert e.p == 0.5
    assert e.n_eff == pytest.approx(3)
    assert (e.lo, e.hi) == (pytest.approx(0.1253, abs=2e-4), pytest.approx(0.8747, abs=2e-4))


def test_one_person_with_two_interviews_counts_as_one_person():
    # weights 2,2,1; p = 3/5; person sums -0.4 and +0.4; var = 2 * 0.32 / 25 = 0.0256
    e = stats.share([("a", 2, 1), ("a", 2, 0), ("b", 1, 1)], Z95)
    assert e.p == pytest.approx(0.6)
    assert e.se == pytest.approx(0.16)
    assert (e.n, e.people) == (3, 2)


def test_nobody_said_it_still_has_an_upper_limit():
    # effective n = 10 people; Wilson upper limit at zero = z^2 / (n + z^2)
    e = stats.share([(i, 1, 0) for i in range(10)], Z95)
    assert (e.p, e.lo) == (0, 0)
    assert e.hi == pytest.approx(3.8415 / 13.8415, abs=1e-4)


def test_nobody_asked_gives_no_estimate():
    assert stats.share([], Z95) is None
    assert stats.share([("a", 1, 1), ("a", 1, 0)], Z95) is None


def test_difference_of_two_separate_arms():
    # Newcombe's own example: 56/70 against 48/80 gives 0.2, limits 0.0524 and 0.3339
    a = stats.wilson(56 / 70, 70, Z95)
    b = stats.wilson(48 / 80, 80, Z95)
    lo, hi = stats.newcombe(56 / 70, *a, 48 / 80, *b)
    assert (lo, hi) == (pytest.approx(0.0524, abs=2e-4), pytest.approx(0.3339, abs=2e-4))


def test_more_findings_tested_means_a_wider_interval():
    assert stats.z_for(1) == pytest.approx(1.95996, abs=1e-4)
    assert stats.z_for(10) == pytest.approx(2.80703, abs=1e-4)


def test_agrees_with_an_independent_cluster_robust_estimate():
    import numpy as np
    import statsmodels.api as sm
    rnd = random.Random(4)
    rows = [(i, w, int(rnd.random() < 0.3)) for i in range(80) for w in [rnd.uniform(0.3, 3)] for _ in range(3)]
    ids, w, y = (np.array(c, dtype=float) for c in zip(*rows, strict=True))
    fit = sm.WLS(y, np.ones(len(y)), weights=w).fit(cov_type="cluster", cov_kwds={"groups": ids.astype(int)})
    e = stats.share(rows, Z95)
    assert e.p == pytest.approx(fit.params[0])
    assert e.se == pytest.approx(fit.bse[0])

import random

import pytest
from scipy import stats

from formstart.km import median, survival


def sample(seed, n=300):
    rng = random.Random(seed)
    obs = []
    for _ in range(n):
        t, c = rng.expovariate(1 / 10), rng.uniform(2, 30)
        obs.append((min(t, c), t <= c))
    return obs


@pytest.mark.parametrize("seed", range(5))
def test_share_and_interval_match_scipy(seed):
    obs = sample(seed)
    data = stats.CensoredData.right_censored([t for t, _ in obs], [not e for _, e in obs])
    sf = stats.ecdf(data).sf
    ci = sf.confidence_interval(confidence_level=0.90)
    for at in (3, 7, 14, 21):
        share, variance = survival(obs, at)
        assert share == pytest.approx(float(sf.evaluate(at)))
        low = float(ci.low.evaluate(at))
        assert share - 1.6448536269514722 * variance**0.5 == pytest.approx(low)


def test_median_matches_scipy_and_can_be_not_reached():
    obs = sample(9)
    data = stats.CensoredData.right_censored([t for t, _ in obs], [not e for _, e in obs])
    sf = stats.ecdf(data).sf
    first = next(q for q, p in zip(sf.quantiles, sf.probabilities, strict=True) if p <= 0.5)
    assert median(obs) == pytest.approx(first)
    assert median([(1.0, True), (5.0, False), (6.0, False)]) is None

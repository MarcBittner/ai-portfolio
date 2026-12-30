import pytest

from peakdesk import queueing as q


def test_erlang_c_known_value():
    assert q.erlang_c(2, 1.0) == pytest.approx(1 / 3)

@pytest.mark.parametrize("rate,service_ms,servers", [(150, 10, 2), (7000, 10, 80), (2.5, 1800, 8)])
def test_formula_matches_replayed_queue(rate, service_ms, servers):
    replay = q.simulate_p99_ms(rate, service_ms, servers, requests=200_000)
    assert q.p99_ms(rate, service_ms, servers) == pytest.approx(replay, rel=0.08)

def test_replicas_needed_is_the_fewest():
    n = q.replicas_needed(3000, 12, 8, 60)
    assert q.holds(3000, 12, n * 8, 60)
    assert not q.holds(3000, 12, (n - 1) * 8, 60)

def test_target_under_the_model_time_is_refused():
    assert q.replicas_needed(10, 100, 8, 400) is None

def test_max_rate_holds_and_more_does_not():
    rate = q.max_rate(10, 12, 8, 60)
    assert q.holds(rate, 12, 80, 60)
    assert not q.holds(rate * 1.01, 12, 80, 60)

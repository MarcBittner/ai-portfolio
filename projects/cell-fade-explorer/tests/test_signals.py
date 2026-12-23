import numpy as np

from cellfade import signals


def trace(dropout):
    return signals.cycle_trace(15, 212, 4.7, 24.0, 5.0, 1.0, dropout)


def test_min_max_keeps_a_short_dip_that_every_nth_misses():
    _, volts, _ = trace(True)
    at, depth = signals.sharpest_dip(volts)
    assert depth > 0.3
    assert signals.dip_on_chart(volts, signals.min_max(volts, 2000), at) == depth
    assert signals.dip_on_chart(volts, signals.every_nth(volts, 2000), at) < 0.05


def test_a_healthy_cycle_has_no_sudden_dip():
    assert signals.sharpest_dip(trace(False)[1])[1] < 0.02


def test_downsampling_respects_the_point_budget():
    _, volts, _ = trace(False)
    for pick in (signals.min_max, signals.every_nth):
        assert 500 < pick(volts, 2000).size <= 2000


def test_discharged_charge_matches_the_cycle_capacity():
    _, _, amps = trace(False)
    out = -amps[amps < 0].sum() / signals.SAMPLE_HZ / 3600
    assert np.isclose(out, 4.7, rtol=0.001)


def test_knee_is_found_only_where_fade_speeds_up():
    n = np.arange(1, 501)
    straight = 5 - 0.001 * n
    bent = straight - 0.004 * np.clip(n - 300, 0, None)
    assert signals.knee(n, straight) is None
    assert abs(signals.knee(n, bent) - 300) <= 10


def test_dq_dv_integrates_back_to_capacity():
    volts, curve = signals.dq_dv(15, 1, 4.9, 22.0, 5.0)
    assert 4.0 < (curve * 0.01).sum() <= 4.9
    assert volts.size == curve.size

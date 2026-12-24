import numpy as np
import pytest

from latelabel.monitor import Log, Settings, calibration_shift, holm, judge, ratio_line, review

W = 30
RECENT_START = 200 - 28 + 1


def make(rate=lambda seg, day: 0.1, delay=lambda n, day, rng: rng.integers(1, W + 1, n), per_day=60, seed=1):
    """200 days of rows, a model that always says 10%, two segments, today = day 200."""
    rng = np.random.default_rng(seed)
    day = np.repeat(np.arange(1, 201), per_day)
    seg = np.tile([0, 1], len(day) // 2)
    hit = rng.random(len(day)) < np.array([rate(s, d) for s, d in zip(seg, day, strict=True)])
    lag = np.where(hit, delay(len(day), day, rng), -1)
    return Log(day=day, score=np.full(len(day), 0.1), delay=lag, segment=seg, names=["A", "B"],
               x=np.zeros((len(day), 0)), features=[])


SET = Settings(as_of=200, window_end=200, weeks=4, tolerance=0.25, window=W)


def test_expected_so_far_by_hand():
    # Four rows scored 0.5 with 100%, 50%, 50% and 0% of outcomes due by now: 0.5 * 2 = 1 expected, not 2.
    line = ratio_line(np.array([1, 0, 0, 0]), np.full(4, 0.5), np.array([1, 0.5, 0.5, 0]), np.zeros(4))
    assert line["expected_now"] == 1 and line["expected_total"] == 2 and line["seen"] == 1
    assert line["ratio"] == 1


def test_interval_by_hand():
    # 99.5 + 0.5 seen: standard error 0.1 on the log scale, so the interval is ratio * exp(-/+0.196).
    y = np.zeros(1000)
    y[:100] = 1
    line = ratio_line(y, np.full(1000, 0.1), np.ones(1000), np.zeros(1000))
    assert line["low"] == pytest.approx(0.8223, abs=2e-3)
    assert line["high"] == pytest.approx(1.2161, abs=2e-3)


def test_holm_by_hand():
    # Sorted 0.01, 0.03, 0.04 times 3, 2, 1 = 0.03, 0.06, 0.04, then made to never fall.
    assert holm([0.04, 0.01, 0.03]) == pytest.approx([0.06, 0.03, 0.06])


def test_calibration_shift_by_hand():
    # Everything scored 0.2, all finished, 1 in 3 happened: odds go from 1/4 to 1/2, a factor of 2.
    y = np.array([1, 0, 0] * 10)
    assert np.exp(calibration_shift(y, np.full(30, 0.2), np.ones(30))) == pytest.approx(2, abs=1e-6)


def test_healthy_model_is_held_although_the_plain_ratio_is_low():
    r = review(make(), SET)
    assert r["plain"]["ratio"] < 0.75 and r["plain"]["alarm"]
    assert r["verdict"]["action"] == "hold"


def test_uniform_rise_is_recalibrated_although_the_plain_ratio_looks_fine():
    r = review(make(rate=lambda s, d: 0.18 if d >= RECENT_START else 0.1), SET)
    assert not r["plain"]["alarm"]
    assert r["verdict"]["action"] == "recalibrate"
    assert 1.5 < r["overall"]["ratio"] < 2.1


def test_one_segment_moving_asks_for_a_retrain_and_names_it():
    r = review(make(rate=lambda s, d: 0.28 if s and d >= RECENT_START else 0.1), SET)
    assert r["verdict"]["action"] == "retrain"
    assert r["verdict"]["segments"] == ["B"]


def test_faster_filing_stops_the_desk_and_gives_a_date():
    fast = make(delay=lambda n, d, rng: np.where(d >= RECENT_START, rng.integers(1, 9, n), rng.integers(1, W + 1, n)))
    r = review(fast, SET)
    assert r["overall"]["ratio"] > 1.25  # corrected with the old speed, this looks like a real rise
    assert r["verdict"]["action"] == "wait"
    assert 200 < r["verdict"]["until"] <= 200 + W


def test_waiting_until_that_date_settles_it():
    fast = make(delay=lambda n, d, rng: np.where(d >= RECENT_START, rng.integers(1, 9, n), rng.integers(1, W + 1, n)))
    until = review(fast, SET)["verdict"]["until"]
    r = review(fast, Settings(as_of=until, window_end=200, weeks=4, tolerance=0.25, window=W))
    assert r["verdict"]["action"] == "hold"
    assert r["finished_only"]


def test_too_few_outcomes_is_a_wait_not_an_all_clear():
    r = review(make(per_day=4), SET)
    assert r["verdict"]["action"] == "wait"
    assert "expected" in r["verdict"]["why"]


def test_outcomes_filed_after_today_are_not_used():
    log = make()
    r = review(log, SET)
    late = log.delay >= 0
    late &= log.day + log.delay > 200
    log.delay[late] = -1
    assert review(log, SET) == r


def test_tolerance_changes_the_answer_and_the_reason():
    log = make(rate=lambda s, d: 0.18 if d >= RECENT_START else 0.1)
    loose = review(log, Settings(as_of=200, window_end=200, weeks=4, tolerance=1.5, window=W))
    assert loose["verdict"]["action"] == "hold"
    assert "150%" in loose["verdict"]["why"]


def test_judge_refuses_a_file_without_enough_history():
    with pytest.raises(ValueError, match="older"):
        review(make(), Settings(as_of=30, window_end=30, weeks=4, tolerance=0.25, window=W))


def test_judge_order_timing_beats_everything():
    line = {"expected_now": 100.0, "ratio": 2.0, "low": 1.8, "high": 2.2}
    out = judge(line, groups=[], spread_p=0.0001, speed_z=-4.0, finished_only=False, tolerance=0.25, until=230)
    assert out["action"] == "wait"

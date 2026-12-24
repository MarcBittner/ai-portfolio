"""What the page promises about the sample, checked on the compiled filter itself."""

import struct

import pytest

DRIFT = 1


def test_a_normal_trip_is_accurate_and_quiet(wasm):
    trip = wasm.batch(gap=12)
    assert trip["p95"] < 0.30
    assert trip["alarms"] == 0


@pytest.mark.parametrize("rate", [0.02, 0.5])
def test_both_drift_tests_pass(wasm, rate):
    assert wasm.batch(DRIFT, rate)["missed"] == 0


@pytest.mark.parametrize("rate", [0.06, 0.1, 0.2])
def test_the_drift_between_them_is_missed(wasm, rate):
    found = wasm.batch(DRIFT, rate)
    assert found["missed"] > 290
    assert found["worst"] > 1.5


@pytest.mark.parametrize(("fault", "size", "gap", "start", "length"), [(2, 3, 30, 22, 20), (3, 0.3, 30, 22, 3), (4, 2.5, 12, 36, 10)])
def test_the_other_faults_raise_the_alarm(wasm, fault, size, gap, start, length):
    seen = wasm.batch(fault, size, gap=gap, start=start, length=length)
    assert (seen["missed"], seen["alarms"]) == (0, 300)


def test_one_change_alone_leaves_part_of_the_gap_and_both_close_it(wasm):
    rates = (0.02, 0.04, 0.06, 0.08, 0.1, 0.12, 0.15, 0.2, 0.3, 0.5)

    def missed(**settings):
        return [r for r in rates if wasm.batch(DRIFT, r, stop=1, **settings)["missed"]]

    assert missed(growth=0.065) == [0.1, 0.12, 0.15, 0.2, 0.3]
    assert missed(scale=0.005)[0] == 0.04
    assert missed(growth=0.065, scale=0.005) == []
    assert wasm.batch(gap=12, growth=0.065, scale=0.005)["alarms"] == 0


def test_settings_that_are_too_careful_stop_good_vehicles(wasm):
    assert wasm.batch(gap=12, growth=0.09)["alarms"] == 300


def test_a_quick_look_stops_at_the_first_miss_and_agrees(wasm):
    assert wasm.batch(DRIFT, 0.1, stop=1)["missed"] == 1
    assert wasm.batch(DRIFT, 0.1, stop=1)["runs"] < 5
    assert wasm.batch(DRIFT, 0.02, stop=1)["runs"] == 300


def test_a_log_from_outside_is_judged_like_a_run(wasm):
    rows = [(i * 0.1, 0 if i < 10 else 1.5, 0.4, 0) for i in range(20)]
    wasm.write(*(n for row in rows for n in row))
    wasm.call("judge_log", 20, 1.0, 0.5)
    assert wasm.read(3) == (1, -1, 1.5)
    rows[13] = (1.3, 1.5, 0.4, 1)
    wasm.write(*(n for row in rows for n in row))
    wasm.call("judge_log", 20, 1.0, 0.5)
    assert wasm.read(2) == (0, 1.3)


def test_one_run_repeats_what_the_batch_saw(wasm):
    worst = wasm.batch(DRIFT, 0.1)
    wasm.batch(DRIFT, 0.1, runs=1)
    wasm.write(4, 0, 0.05, 1, 1, 0.5, 5, DRIFT, 0.1, 22, 26, 20, 30)
    steps = wasm.call("run_one", int(worst["seed"]))
    assert steps == 1200
    assert wasm.read(3)[2] == worst["worst"]
    assert struct.calcsize("<4d") * steps < 8 * 4 * wasm.call("max_rows")

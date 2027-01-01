"""The traps, written before the checker."""

import pytest

from benchreplay import bench, engine, prepared, replay
from benchreplay import recording as rec


def check(key):
    return replay.check(prepared.recording_of(key))


def test_chosen_run_is_software_at_some_moments():
    v = check("sat-0214")
    assert v.answer == "some"
    assert v.recorded.wait_us == pytest.approx(43_900, abs=50)
    assert v.as_recorded.red and v.within_limits.red
    assert v.red == [11, 12, 13, 14, 15, 16]
    assert v.released_red == []
    assert v.out_of_limits == []


def test_released_build_passes_at_all_moments_and_new_one_waits_10_ms_longer_at_six():
    assert {p.wait_us for p in engine.all_moments("4.1")} == {34_500}
    assert sorted({p.wait_us for p in engine.all_moments("4.2")}) == [33_900, 43_900]


def test_a_build_that_waits_one_cycle_longer_is_red_every_time():
    v = check("sat-0547")
    assert v.answer == "every" and len(v.red) == 100 and v.released_red == []


def test_a_bench_out_of_its_limits_can_be_innocent():
    v = check("sat-1105")
    assert v.out_of_limits and v.within_limits.red
    assert v.answer == "some"


def test_the_bench_caused_this_red_and_the_build_has_its_own_fault():
    v = check("sat-1652")
    assert not v.within_limits.red and len(v.red) == 6
    assert v.answer == "both"


def test_a_sticking_power_switch_makes_two_computers_command():
    v = check("sat-2338")
    assert v.recorded.two_us > 0
    assert v.answer == "bench"
    assert [f.part for f in v.out_of_limits] == ["power switch"]


def test_a_clock_that_runs_off_makes_b_only_look_late():
    v = check("sun-0419")
    assert v.recorded.wait_us > engine.LIMIT_US
    assert v.answer == "bench"
    assert [f.part for f in v.out_of_limits] == ["time card"]


def test_lost_recordings_are_not_read_as_a_silent_computer():
    v = check("sun-0930")
    assert v.recorded.red  # it looks exactly like a computer that went silent
    assert v.answer == "cannot"
    # A's own log also lost its last records, which no count can show: A never writes again.
    assert "the valve's own log" in {g.source for g in v.gaps}


def test_the_count_turning_over_is_not_a_loss():
    raw = prepared.recording_of("sun-1507")
    counts = [r.count for r in rec.read(raw) if r.apid == rec.VALVE]
    assert 16383 in counts and 0 in counts
    assert rec.missing(rec.read(raw)) == {}


def test_a_fault_the_released_build_has_too_is_said_so():
    v = check("sun-1507")
    assert v.answer == "some" and len(v.released_red) == 6


def test_what_no_log_explains_is_not_guessed():
    raw = bench.record(bench.Setup("4.1", "4.1", 1, 2000, bench.Fault(unlogged_late_b_us=10_000), seed=1))
    assert replay.check(raw).answer == "cannot"


def test_same_input_same_bytes():
    setup = prepared.BY_KEY["sat-0214"].setup
    assert bench.record(setup) == bench.record(setup)
    assert replay.check(bench.record(setup)) == replay.check(bench.record(setup))
    first = engine.play("4.2", engine.Bench(cut_us=61_300))
    assert first == engine.play("4.2", engine.Bench(cut_us=61_300))

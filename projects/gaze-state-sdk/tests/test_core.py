import pytest

from gazestate import _core, recordings, reference
from gazestate.api import run


@pytest.mark.parametrize("name", list(recordings.RECORDINGS))
def test_core_matches_reference(name):
    assert run(recordings.generate(name))["matches_reference"]


def states(name):
    return [w["state"] or w["withheld"] for w in run(recordings.generate(name))["windows"]]


def test_each_recording_shows_its_case():
    assert set(states("lab-reading")) == {"reading-like"}
    assert set(states("headset-inspection")) == {"sustained attention"}
    assert set(states("tablet-search")) == {"visual search"}
    assert set(states("webcam")) == {"sample rate too low"}
    assert "too much signal lost" in states("headset-blinks")


def test_a_step_in_position_is_one_saccade():
    samples = [(i * 8.0, 0.0 if i < 120 else 5.0, 0.0, True) for i in range(250)]
    events, windows, _ = _core.analyze(samples)
    assert events.count(reference.SACCADE) == 1
    assert windows[0].fixations == 2


def test_lost_samples_never_create_a_saccade():
    samples = [(0.0, 0.0, 0.0, True), (8.0, 0.0, 0.0, False), (16.0, 9.0, 0.0, True)]
    assert _core.analyze(samples)[0] == [1, 0, 1]


@pytest.mark.parametrize("samples", [
    [(8.0, 0.0, 0.0, True), (8.0, 0.0, 0.0, True)],
    [(0.0, float("nan"), 0.0, True)],
    [(0.0, 0.0, 0.0, True), (1e12, 0.0, 0.0, True)],
])
def test_bad_input_is_refused(samples):
    with pytest.raises(ValueError):
        _core.analyze(samples)

import pytest

from sttdelay.serve import arrival_offsets, serve_moment


class Clock:
    def __init__(self):
        self.t = 100.0

    def now(self):
        return self.t

    def sleep(self, seconds):
        assert seconds > 0
        self.t += seconds


def model(clock, calls, seconds=lambda n: 1.0):
    def transcribe(items):
        calls.append(list(items))
        clock.t += seconds(len(items))
        return [f"text {i}" for i in items]
    return transcribe


def test_one_by_one_counts_the_wait_behind_the_others():
    clock, calls = Clock(), []
    texts, delays = serve_moment(["a", "b", "c"], [0.0, 0.0, 0.0], model(clock, calls), False, clock.now, clock.sleep)
    assert calls == [["a"], ["b"], ["c"]]
    assert delays == pytest.approx([1.0, 2.0, 3.0])
    assert texts == ["text a", "text b", "text c"]


def test_a_batch_waits_until_the_last_speaker_has_finished():
    clock, calls = Clock(), []
    _, delays = serve_moment(["a", "b"], [0.0, 0.08], model(clock, calls), True, clock.now, clock.sleep)
    assert calls == [["a", "b"]]
    assert delays == pytest.approx([1.08, 1.0])


def test_one_by_one_starts_at_the_first_arrival_and_serves_in_arrival_order():
    clock, calls = Clock(), []
    texts, delays = serve_moment(["late", "early"], [0.05, 0.0], model(clock, calls, lambda n: 0.01), False,
                                 clock.now, clock.sleep)
    assert calls == [["early"], ["late"]]
    assert delays == pytest.approx([0.01, 0.01])
    assert texts == ["text late", "text early"], "texts come back in the order the items were given"


def test_arrival_offsets_are_the_same_every_time_and_a_lone_speaker_never_waits():
    assert arrival_offsets(1, 7, 0.1) == [0.0]
    first = arrival_offsets(8, 7, 0.1)
    assert first == arrival_offsets(8, 7, 0.1)
    assert min(first) == 0.0 and max(first) <= 0.1 and len(set(first)) == 8

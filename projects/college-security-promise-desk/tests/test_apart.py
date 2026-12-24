"""The solver runs in a process of its own: whatever happens to it, the server stays up."""
import os
import time

from promise import apart


def test_the_answer_comes_back():
    assert apart.run(lambda: [1, 2], seconds=5) == [1, 2]


def test_a_process_that_dies_gives_no_answer():
    assert apart.run(lambda: os.abort(), seconds=5) is None
    assert apart.run(lambda: 1 / 0, seconds=5) is None


def test_a_process_that_takes_too_much_memory_or_time_is_stopped(monkeypatch):
    monkeypatch.setattr(apart, "MEMORY_MB", 30)

    def greedy():
        held = []
        while True:
            held.append(bytearray(b"x" * 1_000_000))
            time.sleep(0.002)

    began = time.monotonic()
    assert apart.run(greedy, seconds=20) is None
    assert time.monotonic() - began < 5
    assert apart.run(lambda: time.sleep(20), seconds=0.1) is None

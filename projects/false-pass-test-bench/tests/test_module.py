"""Expected times worked out on paper: 20 ms frame, FLIGHT 0-8, DISPLAY 8-14, MAINT 14-20."""
import pytest

from falsepass.module import Bench, BenchError, NotInBuild, PortSpec, QueueSpec, Spec


def bench(**kw):
    return Bench(Spec(ports={"ATTITUDE": kw.pop("port", PortSpec(100))},
                      queues={"COMMAND": kw.pop("queue", QueueSpec(3))}, **kw))


def test_overrun_is_cut_at_the_limit():
    b = bench(late_start=2)
    b.overrun("MAINT", ms=10)
    b.wait(21)
    assert b.start_delay("FLIGHT") == 0  # still waiting for the CPU
    b.wait(1)
    assert b.start_delay("FLIGHT") == 2
    assert b.start_delay("DISPLAY") == 0


def test_overrun_without_enforcement_starves_the_next_window():
    b = bench(late_start=None)
    b.overrun("FLIGHT", ms=9)  # holds the CPU 8..17, past all of DISPLAY's window and into MAINT's
    b.wait(20)
    assert (b.start_delay("DISPLAY"), b.start_delay("MAINT")) == (9, 3)


def test_consecutive_misses():
    b = bench(misses=3)
    b.miss_deadline("DISPLAY", times=2)
    b.frames(1)
    b.miss_deadline("DISPLAY", times=2)
    assert b.restarts("DISPLAY") == 0
    b.miss_deadline("DISPLAY")
    assert (b.restarts("DISPLAY"), b.state("DISPLAY"), b.restarts("FLIGHT")) == (1, "STARTING", 0)


def test_total_misses():
    b = bench(misses=3, misses_consecutive=False)
    b.miss_deadline("DISPLAY", times=2)
    b.frames(1)
    b.miss_deadline("DISPLAY")
    assert b.restarts("DISPLAY") == 1


def test_restart_time_is_inclusive():
    b = bench(restart_ms=60)
    b.restart("MAINT")
    b.wait(59)
    assert b.state("MAINT") == "STARTING"
    b.wait(1)
    assert b.state("MAINT") == "RUNNING"


def test_message_age_exact_and_checked_only_at_frame_start():
    exact, framed = bench(), bench(port=PortSpec(100, checked_at_frame_start=True))
    for b in (exact, framed):
        assert b.read("ATTITUDE").status == "EMPTY"
        b.write("ATTITUDE", 7)
        b.wait(100)
        assert (b.read("ATTITUDE").value, b.read("ATTITUDE").status) == (7, "VALID")
        b.wait(1)
    assert exact.read("ATTITUDE").status == "INVALID"
    assert framed.read("ATTITUDE").status == "VALID"
    framed.wait(18)
    assert framed.read("ATTITUDE").status == "VALID"  # 119 ms
    framed.wait(1)
    assert framed.read("ATTITUDE").status == "INVALID"  # 120 ms


@pytest.mark.parametrize(("spec", "answers", "received"), [
    (QueueSpec(3), ["OK", "OK", "OK", "FULL"], [0, 1, 2, None]),
    (QueueSpec(3, when_full="overwrite_oldest"), ["OK"] * 4, [1, 2, 3, None]),
    (QueueSpec(3, when_full="damage_newest"), ["OK", "OK", "OK", "FULL"], [0, 1, 3, None]),
    (QueueSpec(3, when_full="drop"), ["OK"] * 4, [0, 1, 2, None]),
    (QueueSpec(3, newest_first=True), ["OK", "OK", "OK", "FULL"], [2, 1, 0, None]),
])
def test_queue(spec, answers, received):
    b = bench(queue=spec)
    assert [b.send("COMMAND", i) for i in range(4)] == answers
    assert [b.receive("COMMAND") for _ in range(4)] == received


def test_takeover_and_gaps():
    b = bench(takeover_ms=250)
    b.stop_heartbeat()
    b.wait(249)
    assert (b.active_channel(), b.takeover_ms()) == ("PRIMARY", None)
    b.resume_heartbeat()
    b.wait(500)
    b.stop_heartbeat()
    b.wait(250)
    assert (b.active_channel(), b.takeover_ms()) == ("STANDBY", 250)
    summed = bench(takeover_ms=250, gaps_add_up=True)
    summed.stop_heartbeat()
    summed.wait(200)
    summed.resume_heartbeat()
    summed.stop_heartbeat()
    summed.wait(50)
    assert summed.active_channel() == "STANDBY"


def test_bench_refuses_what_it_does_not_have():
    b = bench()
    with pytest.raises(NotInBuild, match="GPS"):
        b.read("GPS")
    with pytest.raises(BenchError, match="RADIO"):
        b.restart("RADIO")
    with pytest.raises(BenchError, match="whole"):
        b.wait(1.5)
    with pytest.raises(BenchError, match="60 s"):
        b.wait(60_001)


def test_reset_starts_from_zero():
    b = bench()
    b.write("ATTITUDE", 1)
    b.miss_deadline("DISPLAY", times=3)
    b.reset()
    assert (b.read("ATTITUDE").status, b.restarts("DISPLAY"), b.now()) == ("EMPTY", 0, 0)

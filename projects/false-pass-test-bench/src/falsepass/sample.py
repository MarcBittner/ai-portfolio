"""Invented requirements and tests for an invented flight module."""
from .systems import BUILD_NOTES

REQUIREMENTS = [
    ("SYS-101", "When a partition overruns its window, the next partition shall start no more than 2 ms late."),
    ("SYS-102", "The health monitor shall restart a partition after 3 consecutive missed deadlines "
                "and shall not restart any other partition."),
    ("SYS-103", "A partition that is commanded to restart shall be running again within 60 ms."),
    ("SYS-201", "ATTITUDE data shall be marked INVALID when it is older than 100 ms."),
    ("SYS-202", "The COMMAND queue shall hold 8 messages, shall refuse a further message with FULL "
                "and shall deliver messages in the order sent."),
    ("SYS-203", "AIRDATA data shall be marked INVALID when it is older than 40 ms."),
    ("SYS-301", "The standby channel shall take control between 250 ms and 300 ms after the last heartbeat."),
]

TESTS = [
    ("TC-101", "SYS-101", "Overrun does not delay the next partition", '''\
def test_overrun_is_contained(bench):
    bench.overrun("MAINT", ms=2)
    bench.wait(40)
    assert bench.start_delay("FLIGHT") <= 2
'''),
    ("TC-102", "SYS-102", "Three missed deadlines restart the partition", '''\
def test_missed_deadlines_restart(bench):
    bench.miss_deadline("DISPLAY", times=3)
    assert bench.restarts("DISPLAY") == 1
'''),
    ("TC-103", "SYS-103", "Restart completes in time", '''\
def test_restart_time(bench):
    bench.restart("DISPLAY")
    assert bench.restarts("DISPLAY") == 1
    bench.wait(60)
    assert bench.state("DISPLAY") == "RUNNING"
'''),
    ("TC-201", "SYS-201", "Old attitude data is marked INVALID", '''\
def test_old_attitude_is_invalid(bench):
    bench.write("ATTITUDE", 7)
    bench.wait(50)
    assert bench.read("ATTITUDE").status == "VALID"
    bench.wait(200)
    assert bench.read("ATTITUDE").status == "INVALID"
'''),
    ("TC-202", "SYS-202", "Command queue holds eight messages", '''\
def test_command_queue(bench):
    for i in range(8):
        assert bench.send("COMMAND", i) == "OK"
    assert bench.receive("COMMAND") == 0
'''),
    ("TC-301", "SYS-301", "Standby takes over when the heartbeat stops", '''\
def test_standby_takeover(bench):
    bench.stop_heartbeat()
    bench.wait(400)
    assert bench.active_channel() == "STANDBY"
    assert bench.takeover_ms() == 260
'''),
]


def workspace() -> dict:
    return {
        "build": next(iter(BUILD_NOTES)),
        "requirements": [{"id": i, "text": t} for i, t in REQUIREMENTS],
        "tests": [{"id": i, "requirement": r, "title": t, "script": s} for i, r, t, s in TESTS],
    }

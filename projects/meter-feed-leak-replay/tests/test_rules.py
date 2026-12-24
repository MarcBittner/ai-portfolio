from datetime import datetime

from leakreplay import rules
from leakreplay.pipeline import Interval

METER = {
    "id": "m",
    "timezone": "America/New_York",
    "work_start": "07:00",
    "work_end": "18:00",
    "work_days": [0, 1, 2, 3, 4],
    "night_lpm": 8,
    "burst_lpm": 150,
}


def at(clock, day=15):
    return int(datetime.fromisoformat(f"2026-12-{day}T{clock}:00-05:00").timestamp())


def flow(start, minutes, lpm, kind="ok"):
    return [Interval(t, t + 300, lpm * 5, kind) for t in range(at(start), at(start) + minutes * 60, 300)]


def fire(intervals, planned=(), sustain=45):
    return rules.evaluate(intervals, METER, list(planned), sustain)


def test_night_flow_alarms_once_when_it_has_lasted_long_enough():
    assert fire(flow("23:00", 40, 18))[0] == []
    (alarm,) = fire(flow("23:00", 120, 18))[0]
    assert (alarm["kind"], alarm["at"], alarm["end"]) == ("sustained", at("23:45"), at("23:00") + 7200)


def test_working_hours_flow_is_not_a_night_leak():
    assert fire(flow("09:00", 120, 40))[0] == []


def test_a_quiet_reading_restarts_the_clock():
    assert fire(flow("22:00", 30, 18) + flow("22:30", 5, 0) + flow("22:35", 30, 18))[0] == []


def test_burst_alarms_at_any_hour_and_planned_use_does_not_silence_it():
    plan = [{"meter_id": "m", "start": at("09:00"), "end": at("11:00"), "max_lpm": 30, "label": "flush"}]
    (alarm,) = fire(flow("09:00", 10, 200), plan)[0]
    assert alarm["kind"] == "burst"


def test_planned_use_holds_the_alarm_only_up_to_its_ceiling():
    plan = [{"meter_id": "m", "start": at("20:00"), "end": at("23:00"), "max_lpm": 30, "label": "curing"}]
    alarms, held = fire(flow("20:00", 180, 24), plan)
    assert alarms == []
    assert [h["label"] for h in held] == ["curing"]
    assert fire(flow("20:00", 180, 45), plan)[0][0]["kind"] == "sustained"


def test_gap_average_above_threshold_overnight_counts_and_is_marked_estimated():
    gap = [Interval(at("23:00"), at("23:00") + 3600, 1200, "gap")]
    (alarm,) = fire(gap)[0]
    assert alarm["estimated"] and alarm["at"] == at("23:00") + 3600


def test_gap_reaching_into_working_hours_cannot_be_judged_as_night_flow():
    assert fire([Interval(at("06:00"), at("09:00"), 3600, "gap")])[0] == []

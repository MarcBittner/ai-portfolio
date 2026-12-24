"""The leak rule. It returns the alarms that would close a valve, and those a planned use held back."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def _clock(text: str) -> int:
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)


def touches_working_hours(start: int, end: int, meter: dict) -> bool:
    zone = ZoneInfo(meter["timezone"])
    opens, closes = _clock(meter["work_start"]), _clock(meter["work_end"])
    first = datetime.fromtimestamp(start, zone).date()
    days = (datetime.fromtimestamp(end, zone).date() - first).days
    for offset in range(min(days, 7) + 1):
        day = first + timedelta(days=offset)
        if day.weekday() not in meter["work_days"]:
            continue
        midnight = datetime(day.year, day.month, day.day, tzinfo=zone)
        if start < (midnight + timedelta(minutes=closes)).timestamp() and end > (
            midnight + timedelta(minutes=opens)
        ).timestamp():
            return True
    return False


def covering_plan(interval, meter_id: str, planned: list):
    """The planned use that explains this flow. Flow above its ceiling is not explained."""
    for plan in planned:
        if (plan["meter_id"] == meter_id and plan["start"] <= interval.start and interval.end <= plan["end"]
                and interval.lpm <= plan["max_lpm"]):
            return plan
    return None


def _runs(intervals: list, qualifies) -> list:
    runs, current = [], []
    for interval in intervals:
        if current and (not qualifies(interval) or interval.start != current[-1].end):
            runs.append(current)
            current = []
        if qualifies(interval):
            current.append(interval)
    if current:
        runs.append(current)
    return runs


def _alarm(meter_id: str, kind: str, run: list, at: int) -> dict:
    return {
        "meter_id": meter_id,
        "kind": kind,
        "start": run[0].start,
        "at": at,
        "end": run[-1].end,
        "litres": round(sum(i.litres for i in run)),
        "peak_lpm": round(max(i.lpm for i in run), 1),
        "estimated": any(i.kind == "gap" for i in run),
    }


def _sustained(intervals: list, meter: dict, planned: list, minutes: int) -> list:
    def qualifies(i):
        return (i.lpm >= meter["night_lpm"] and not touches_working_hours(i.start, i.end, meter)
                and not covering_plan(i, meter["id"], planned))

    alarms = []
    for run in _runs(intervals, qualifies):
        for interval in run:
            if interval.end - run[0].start >= minutes * 60:
                alarms.append(_alarm(meter["id"], "sustained", run, interval.end))
                break
    return alarms


def evaluate(intervals: list, meter: dict, planned: list, minutes: int) -> tuple:
    bursts = [_alarm(meter["id"], "burst", run, run[0].end)
              for run in _runs(intervals, lambda i: i.lpm >= meter["burst_lpm"])]
    sustained = _sustained(intervals, meter, planned, minutes)
    held = []
    for quiet in _sustained(intervals, meter, [], minutes) if planned else []:
        # Plan first: there are at most 50 of them, and there can be thousands of runs.
        plan = next((p for p in planned if p["meter_id"] == meter["id"]
                     and p["start"] < quiet["end"] and p["end"] > quiet["start"]), None)
        if plan and not any(a["start"] < quiet["end"] and a["end"] > quiet["start"] for a in sustained):
            held.append({**quiet, "label": plan["label"]})
    return sorted(bursts + sustained, key=lambda a: a["at"]), held

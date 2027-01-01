"""Judges the hand-over on the contract's words, with the duty list and the time zones of that day."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .data import load

HOME = ZoneInfo("America/New_York")


def at(date: str, hhmm: str) -> datetime:
    return datetime.fromisoformat(f"{date}T{hhmm}").replace(tzinfo=HOME)


def on_duty(moment: datetime, shifts: dict) -> str | None:
    for role, shift in shifts.items():
        local = moment.astimezone(ZoneInfo(shift["zone"])).strftime("%H:%M")
        if shift["from"] <= local < shift["to"]:
            return role
    return None


def judge(case: dict, limit: int = 15) -> dict:
    duty = load("duty.json")
    current = duty["lists"][duty["current"]]
    decided = at(case["date"], case["decided"])
    calls = [c for c in case["calls"] if c["channel"] == "phone"]
    for call in calls:
        when = at(case["date"], call["at"])
        if when - decided > timedelta(minutes=limit):
            continue
        if "answered" not in call:
            missing = f"whether the call at {call['at']} was answered"
            return {"result": "unknown", "fault": "-", "minutes": None, "missing": missing}
        if call["answered"] and call["answered_by"] == on_duty(when, current["shifts"]):
            return {"result": "kept", "fault": "-", "minutes": _gap(decided, when)}
    used = duty["lists"][case["list_used"]]
    followed_our_old_list = (
        case["list_used"] != duty["current"]
        and used["sent_by"] == "us"
        and any(c["to"] == on_duty(at(case["date"], c["at"]), used["shifts"]) for c in calls)
    )
    return {
        "result": "broken",
        "fault": "ours" if followed_our_old_list else "partner",
        "minutes": _gap(decided, at(case["date"], case["learned"])),
    }


def _gap(a: datetime, b: datetime) -> int:
    return int((b - a).total_seconds() // 60)

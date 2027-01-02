"""The alarm rule, and what a release looks like under it."""

from dataclasses import dataclass
from functools import cache

from . import releases

PERIODS = 5
MISSING = "notBreaching"
RETURN_MINUTES = 1  # made up: how long putting everyone back takes
NOTICE_TARGET = 10
BACK_TARGET = 15
WATCHED = {"server": "server errors", "lost": "uploads without a saved video"}


@dataclass(frozen=True)
class Alarm:
    watch: str
    above: int
    datapoints: int


def states(values, above, datapoints, periods, missing):
    """The state after each one-minute period: `datapoints` of the last `periods` above `above`.

    None is a minute without data. Only the last `periods` minutes are looked at; CloudWatch can reach
    further back when minutes are empty, so the page's own setting never leaves a minute empty.
    """
    out, state = [], "INSUFFICIENT_DATA"
    for i in range(len(values)):
        window = [values[j] if j >= 0 else None for j in range(i - periods + 1, i + 1)]
        present = [v for v in window if v is not None]
        over = sum(v > above for v in present)
        empty = periods - len(present)
        if missing == "notBreaching":
            state = "ALARM" if over >= datapoints else "OK"
        elif missing == "breaching":
            state = "ALARM" if over + empty >= datapoints else "OK"
        elif missing == "ignore":
            if over >= datapoints:
                state = "ALARM"
            elif len(present) - over > periods - datapoints:
                state = "OK"
        elif missing == "missing":
            state = "INSUFFICIENT_DATA" if not present else "ALARM" if over >= datapoints else "OK"
        else:
            raise ValueError(missing)
        out.append(state)
    return out


def _percent(part, whole):
    return 100 * part / whole if whole else None


def series(minutes, watch):
    """One value a minute, from the new version's uploads alone."""
    out = []
    for m in minutes:
        if watch == "server":
            out.append(_percent(sum((u.answer["status"] or 0) >= 500 for u in m.new), len(m.new)))
        elif watch == "errors":  # every error answer, 4xx or 5xx; a phone that drops the line counts as a 4xx
            out.append(_percent(sum(u.answer["status"] is None or u.answer["status"] >= 400 for u in m.new), len(m.new)))
        else:
            counted = [u for u in m.new if not u.own_mistake]
            out.append(_percent(sum(u.lost for u in counted), len(counted)))
    return out


def percent_lost(minutes, both_versions):
    counted = [u for m in minutes for u in m.new if not u.own_mistake]
    lost, tried = sum(u.lost for u in counted), len(counted)
    if both_versions:
        lost += sum(m.old_lost for m in minutes)
        tried += sum(m.old_tries for m in minutes)
    return 100 * lost / tried


def noticed_after(values, alarm):
    """Minutes after the release at which the alarm goes off: the end of the minute that tipped it."""
    for i, state in enumerate(states(values, alarm.above, alarm.datapoints, PERIODS, MISSING)):
        if state == "ALARM":
            return i + 1 if i + 1 < releases.MINUTES else None
    return None


@dataclass(frozen=True)
class Result:
    noticed: int | None
    back: int | None
    lost: tuple


def run(minutes, alarm):
    noticed = noticed_after(series(minutes, alarm.watch), alarm)
    back = None if noticed is None else min(noticed + RETURN_MINUTES, releases.MINUTES)
    end = releases.MINUTES if back is None else back
    return Result(noticed, back, tuple((i, u) for i in range(end) for u in minutes[i].new if u.lost))


@cache
def _saved_series(watch):
    return tuple((s, series(releases.traffic(s), watch)) for s in releases.saved_releases())


def score(alarm, held_out=None):
    """How many of the saved releases this alarm stops. held_out: None for all, True or False for one group."""
    out = {"bad": 0, "bad_stopped": 0, "good": 0, "good_stopped": 0}
    for spec, values in _saved_series(alarm.watch):
        if held_out is not None and spec["held_out"] != held_out:
            continue
        kind = "bad" if spec["bad"] else "good"
        out[kind] += 1
        out[kind + "_stopped"] += noticed_after(values, alarm) is not None
    return out


@cache
def best(watch):
    """The limit with the most right calls on the 40 releases that were not kept aside."""

    def rank(alarm):
        s = score(alarm, held_out=False)
        return (s["bad_stopped"] + s["good"] - s["good_stopped"], -s["good_stopped"], alarm.above, alarm.datapoints)

    return max((Alarm(watch, x, m) for x in range(1, 51) for m in range(1, PERIODS + 1)), key=rank)


def clock(minute):
    return f"{9 + minute // 60}:{minute % 60:02d}"


def _videos(n):
    return "1 video was" if n == 1 else f"{n} videos were"


def sentence(result):
    n = len(result.lost)
    if result.noticed is not None:
        return f"Stopped at {clock(result.noticed)}. {_videos(n)} lost, and everyone is back on the old version at {clock(result.back)}."
    if not n:
        return "Not stopped. No videos were lost."
    ok = sum(u.answer["status"] in (200, 302) for _, u in result.lost)
    said = "every answer said OK" if ok == n else f"the server answered OK to {ok} of those uploads"
    return f"Not stopped. {_videos(n)} lost by {clock(releases.MINUTES)}, and {said}."


def _answer(upload):
    a = upload.answer
    return {k: a[k] for k in ("file", "content_length", "status", "saved", "script_ran", "post_empty", "files_empty", "upload_error", "log", "php")}


def report(alarm):
    """Everything the page shows about the Saturday release under this alarm."""
    minutes = releases.traffic(releases.HEADLINE)
    result = run(minutes, alarm)
    end = releases.MINUTES if result.back is None else result.back
    picture = []
    for i, m in enumerate(minutes):
        counted = [u for u in m.new if not u.own_mistake] if i < end else []
        picture.append({"tried": len(counted), "saved": sum(not u.lost for u in counted)})
    ask = [{"minute": i, "time": clock(i), "athlete": u.athlete, "mb": u.mb} for i, u in result.lost]
    return {
        "alarm": {"watch": alarm.watch, "above": alarm.above, "datapoints": alarm.datapoints},
        "sentence": sentence(result),
        "short": f"stopped at {clock(result.noticed)}, {len(result.lost)} lost" if result.noticed is not None else f"not stopped, {len(result.lost)} lost",
        "noticed": result.noticed,
        "back": result.back,
        "notice_target": NOTICE_TARGET,
        "back_target": BACK_TARGET,
        "lost": len(result.lost),
        "picture": picture,
        "ask_again": ask,
        "example": _answer(result.lost[0][1]) if result.lost else None,
        "score": score(alarm),
    }

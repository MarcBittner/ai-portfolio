"""Replays one log under every set of code changes and picks the cheapest set that keeps homes on time."""
from collections import Counter
from itertools import combinations

from .log import Line
from .pipeline import RETRY_AFTER_MS, SHORT_TTL_S, WRITE, WRITE_IF_NEWER, replay, schedule_from
from .trace import by_home, feed_conflict, late_homes

CHANGES = {
    "version_check": ("Refuse older versions",
                      "The store and the index write a home only when the version is newer than the one they hold."),
    "retry": ("Try failed writes again", f"A failed write or clear is tried again after {RETRY_AFTER_MS // 1000} s."),
    "fill_check": ("Refuse to save an old page",
                   "A clear leaves its version behind. A page older than that version is not saved."),
    "short_ttl": ("Keep pages for a short time", f"A saved page lives {SHORT_TTL_S} s."),
    "sweep": ("Compare with the feed on a timer",
              "A job compares every home with the feed's list of changes and repairs what differs."),
}
SQL = {"today": WRITE.format(table="listings"), "version_check": WRITE_IF_NEWER.format(table="listings")}
MAX_WINDOW_MS = 24 * 3600 * 1000


class CompareError(ValueError):
    pass


def _key(x: Line) -> tuple:
    return x.t, x.kind, x.home, x.ver, x.msg, x.result


def _names(changes) -> str:
    return " + ".join(CHANGES[c][0] for c in changes) or "Change nothing"


def _worst(schedule, chosen, sweep_s, end, target_s):
    """A timer can be lucky with its start, so it is tried with three start times and the worst of each counts."""
    log, reads, late, wrong_views = [], 0, set(), 0
    for third in (3, 1, 2) if "sweep" in chosen else (3,):
        log, n = replay(schedule, chosen, sweep_s, sweep_s * third / 3)
        homes, views = late_homes(log, end, target_s)
        reads, wrong_views = max(reads, n), max(wrong_views, views)
        late.update(homes)
    return log, reads, sorted(late), wrong_views


def compare(lines: list[Line], target_s: int, read_limit: float, sweep_min: int, days: dict[str, float]) -> dict:
    if not lines:
        raise CompareError("The log has no line this tool can use")
    end = lines[-1].t
    if end - lines[0].t > MAX_WINDOW_MS:
        raise CompareError("The log covers more than 24 hours. Cut it to one day")
    schedule = schedule_from(lines)
    undecided = sorted(home for home, rows in by_home(lines).items()
                       if (known := [x.ver for x in rows if x.kind.startswith("feed.")]) and feed_conflict(rows, max(known)))
    options = []
    base_reads = reproduced = 0
    first_difference = None
    for size in range(len(CHANGES) + 1):
        for chosen in combinations(sorted(CHANGES), size):
            log, reads, late, wrong_views = _worst(schedule, chosen, sweep_min * 60, end, target_s)
            if not chosen:
                base_reads = reads
                left = Counter(map(_key, log))
                for x in lines:
                    if left[_key(x)] > 0:
                        left[_key(x)] -= 1
                        reproduced += 1
                    elif first_difference is None:
                        first_difference = x.no
                extra = sum(left.values())
            options.append({"changes": list(chosen), "days": round(sum(days[c] for c in chosen), 2),
                            "late": [h for h in late if h not in undecided], "wrong_views": wrong_views, "reads": reads,
                            "read_multiple": round(reads / max(base_reads, 1), 1)})
    today = options[0]
    faithful = reproduced == len(lines) and not extra
    for o in options:
        o["in_reads"] = o["reads"] <= read_limit * max(base_reads, 1) or not o["changes"]
        o["breaks"] = [h for h in o["late"] if h not in today["late"]]
    allowed = [o for o in options if o["in_reads"]]
    best = min(allowed, key=lambda o: (len(o["late"]), o["days"], len(o["changes"]), o["wrong_views"], o["reads"]))
    result = {
        "options": options, "log_lines": len(lines), "reproduced": reproduced, "extra": extra, "undecided": undecided,
        "first_difference": first_difference, "best": best if faithful else None, "met": faithful and not best["late"],
        "changes": {k: {"name": n, "text": t} for k, (n, t) in CHANGES.items()}, "sql": SQL, "parts": [], "why": [],
    }
    if faithful:
        find = {tuple(o["changes"]): o for o in options}
        for part in best["changes"]:
            without = find[tuple(c for c in best["changes"] if c != part)]
            result["parts"].append({"change": part, "late_without": without["late"]})
        result["why"] = _why(options, best, read_limit)
    return result


def _homes(homes: list[str]) -> str:
    return f"{len(homes)} {'home' if len(homes) == 1 else 'homes'}"


def _why(options: list[dict], best: dict, read_limit: float) -> list[str]:
    if not best["changes"]:
        return ["Every home reached every screen inside the target. There is nothing to fix for this target."
                if not best["late"] else "No set of changes inside the read limit does better than today."]
    out = []
    cheaper = [o for o in options if o["changes"] and o["days"] < best["days"] and o["in_reads"]]
    if cheaper:
        near = min(cheaper, key=lambda o: (len(o["late"]), o["days"]))
        out.append(f"The best cheaper set is {_names(near['changes'])} ({near['days']:g} days). "
                   f"It leaves {_homes(near['late'])} late.")
    banned = [o for o in options if not o["in_reads"]
              and (len(o["late"]), o["days"]) < (len(best["late"]), best["days"])]
    if banned:
        over = min(banned, key=lambda o: (len(o["late"]), o["days"]))
        out.append(f"{_names(over['changes'])} would do better ({over['days']:g} days, {_homes(over['late'])} late), but "
                   f"it reads the store {over['read_multiple']:g} times as often as today. Your limit is {read_limit:g}.")
    harmful = [o for o in options if o["breaks"] and len(o["changes"]) == 1]
    for o in harmful:
        reason = ": the second attempt writes an old version over a newer one" if o["changes"] == ["retry"] else ""
        out.append(f"{_names(o['changes'])} on its own breaks {_homes(o['breaks'])} that reached buyers on time today"
                   f"{reason}.")
    return out

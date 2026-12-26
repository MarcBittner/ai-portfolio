"""Looks for the settings that this history supports, one at a time, and measures each with a replay."""
import math
from collections import defaultdict
from dataclasses import dataclass

from .config import CLASS_PATH, Config, tidy
from .gate import words
from .replay import MONTH, History, Replay


@dataclass
class Plan:
    steps: list[dict]
    notes: list[str]
    config: Config


def between(low: float, high: float) -> float:
    """The roundest number near the middle with low <= number < high."""
    middle = (low + high) / 2
    for step in (5, 1, 0.1, 0.01):
        for k in (round(middle / step), math.floor(middle / step), math.ceil(middle / step)):
            v = round(k * step, 4)
            if 0 < v and low <= v < high:
                return v
    return low


def just_below(error: float) -> list[float]:
    whole, tenth = math.ceil(error) - 1, round((math.ceil(round(error * 10, 4)) - 1) / 10, 1)
    return [float(v) for v in (whole, tenth) if 0 < v < error]


def _score(r: Replay) -> tuple[int, int]:
    return r.counts["missed"], r.counts["false_alarms"]


def make_plan(h: History, start: Config, budget: int, declined: frozenset | set = frozenset()) -> Plan:
    steps, notes, now = [], [], start

    def take(path: str, value, why: str):
        nonlocal now
        before = h.replay(now)
        now = now.with_value(path, value)
        steps.append({"path": path, "value": value, "text": words(path, value), "why": why,
                      "before": before.counts, "after": h.replay(now).counts})

    # Order matters: a tolerance measured before distributions and gaps are dealt with would be fitted to noise.
    current = h.replay(now)
    if now.when_input_missing == "pass" and current.counts["passed_untested"] and "when_input_missing" not in declined:
        hit = [r for r in current.rows if r["reason"] == "input missing" and r["result"] == "pass"]
        bad = [r for r in hit if r["outcome"] == "missed"]
        why = f"{len(hit)} fund-days had no NAV or benchmark to compare, and the check let them pass."
        if bad:
            why += f" One of them was a known error: {bad[0]['fund']}, {bad[0]['nav_date']}."
        take("when_input_missing", "not_tested", why)

    current = h.replay(now)
    if now.distributions == "ignore" and h.files.distributions and "distributions" not in declined:
        trial = h.replay(now.with_value("distributions", "add_back"))
        if _score(trial) <= _score(current):
            fixed = current.counts["false_alarms"] - trial.counts["false_alarms"]
            why = "On the ex-date the NAV drops by the amount paid out. That is not an error."
            why += f" {fixed} false alarm{'s' if fixed != 1 else ''} came from this." if fixed > 0 else \
                " It changes no result yet, but it would once a tolerance gets tighter."
            take("distributions", "add_back", why)
        else:
            notes.append("Adding distributions back would make the result worse on this history. Check the amounts and "
                         "ex-dates in the distribution file.")

    current = h.replay(now)
    if current.counts["missed"] and "unchanged_nav_days" not in declined:
        trials = [(_score(h.replay(now.with_value("unchanged_nav_days", n))), -n) for n in range(1, 6)]
        allowed = [t for t in trials if _monthly(t[0][1], current) <= max(budget, _monthly(_score(current)[1], current))]
        if allowed:
            best, n = min(allowed)
            if best[0] < current.counts["missed"]:
                take("unchanged_nav_days", -n,
                     f"A NAV that repeats for {-n} business day{'s' if n != -1 else ''} in a row points to a price feed "
                     "that stopped. The move is too small for a tolerance to see.")

    for asset_class in h.classes:
        path = CLASS_PATH + asset_class
        value, why, note = _tolerance(h, now, asset_class, budget)
        if note:
            notes.append(note)
        if value is not None and path not in declined:
            take(path, value, why)
    return Plan(steps, notes, now)


def _monthly(false_alarms: int, r: Replay) -> float:
    return false_alarms * MONTH / r.counts["days"]


def _tolerance(h: History, c: Config, asset_class: str, budget: int) -> tuple[float | None, str, str]:
    """Value to propose, the reason, and a note on what no tolerance can solve."""
    run = h.replay(c)
    rows = [r for r in run.rows if r["asset_class"] == asset_class
            and r["reason"] in ("over tolerance", "within tolerance")]
    size: dict[bool, list[tuple[float, dict]]] = defaultdict(list)
    for r in rows:
        size[r["known_error"] is not None].append((abs(r["difference_bps"]), r))
    errors, normal = sorted(s for s, _ in size[True]), sorted(s for s, _ in size[False])
    now = c.tolerance_for(asset_class)
    missed, false = sum(s <= now for s in errors), sum(s > now for s in normal)
    if not missed and not false:
        return None, "", ""
    funds = ", ".join(sorted({r["fund"] for _, r in size[True] + size[False] if r["outcome"] in ("missed", "false alarm")}))
    if not errors:
        return None, "", (f"{funds}: {false} false alarm{'s' if false != 1 else ''} stay. There is no known error in "
                          f"{asset_class}, so this history cannot show what a higher tolerance would miss.")
    top, low = (normal[-1] if normal else 0.0), errors[0]
    evidence = (f"In {asset_class} the largest normal day differs by {top:.1f} bps and the smallest known error by "
                f"{low:.1f} bps.")
    if top < low:
        value = between(top, low)
        return value, (f"{evidence} {tidy(value)} bps separates them. Based on {len(normal)} normal days and " \
                      f"{len(errors)} known error{'s' if len(errors) != 1 else ''}."), ""

    others = run.counts["false_alarms"] - false
    options = []
    for value in {v for e in errors for v in just_below(e)}:
        m, f = sum(s <= value for s in errors), sum(s > value for s in normal)
        if (m, f) < (missed, false) and (_monthly(others + f, run) <= budget or f < false):
            options.append((m, f, abs(value - round(value)), -value))
    note = f"{funds}: {evidence} No tolerance separates them."
    if options:
        m, f, _, value = min(options)
        return -value, (f"{evidence} No tolerance separates them. {tidy(-value)} bps misses {m} and gives {f} false "
                        f"alarm{'s' if f != 1 else ''} in {run.counts['days']} days."), ""
    if missed:
        best = just_below(low)
        f = sum(s > best[0] for s in normal) if best else len(normal)
        return None, "", (f"{note} Catching every known error would cost {f} false alarms in {run.counts['days']} days, "
                          f"over your limit of {budget} a month.")
    return None, "", (f"{note} The {false} false alarm{'s' if false != 1 else ''} are the price of catching the error at "
                      f"{tidy(now)} bps.")

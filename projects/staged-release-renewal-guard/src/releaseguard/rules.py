"""The one decision, used by the page, the command and the proof."""

import math
from dataclasses import dataclass

from .stats import interval, per_start, proportion

GUARDS = ("renewals", "cancellations", "crash_free")
TAU = {"renewals": 0.04, "cancellations": 0.01, "crash_free": 0.005, "trials": 0.02, "first_payments": 0.01}
# The accepted fall is chosen in renewal points; the other two guards are tighter in proportion.
MARGIN_PER_POINT = {"renewals": 0.01, "cancellations": 0.01 / 3, "crash_free": 0.01 / 6}
MIN_UNITS = 200
# Below this many users the rates still swing, so the size still needed assumes the two versions are equal.
STEADY_UNITS = 1000
ALPHA = 0.05
SPLIT_ALPHA = 0.001


@dataclass(frozen=True)
class Arm:
    users: int = 0
    free: int = 0
    trials: int = 0
    payments: int = 0
    subs: int = 0
    cancels: int = 0
    due: int = 0
    renewed: int = 0
    starts: int = 0
    crashes: int = 0
    starts_sq: int = 0
    crashes_sq: int = 0
    starts_crashes: int = 0


def split_check(new_users: int, old_users: int, share: int) -> dict:
    """Sample ratio mismatch: a chi-square test that the users split as they were set to."""
    total = new_users + old_users
    seen = new_users / total if total else 0.0
    p = 1.0
    if total >= 100:
        expected = total * share / 100
        chi2 = (new_users - expected) ** 2 / expected + (new_users - expected) ** 2 / (total - expected)
        p = math.erfc(math.sqrt(chi2 / 2))
    return {"ok": p >= SPLIT_ALPHA, "set": share, "seen": round(100 * seen, 2), "new": new_users, "old": old_users}


def _values(name: str, a: Arm) -> tuple[float, float, int]:
    """Rate, variance and the number of units behind it."""
    if name == "crash_free":
        rate, var = per_start(a.users, a.starts, a.crashes, a.starts_sq, a.crashes_sq, a.starts_crashes)
        return 1 - rate, var, a.users
    x, n = {
        "renewals": (a.renewed, a.due),
        "cancellations": (a.cancels, a.subs),
        "trials": (a.trials, a.free),
        "first_payments": (a.payments, a.free),
    }[name]
    return *proportion(x, n), n


def _metric(name: str, new: Arm, old: Arm, margin_points: int) -> dict:
    new_rate, new_var, new_units = _values(name, new)
    old_rate, old_var, old_units = _values(name, old)
    # `gain` is positive when the new version is better, whichever way the rate runs.
    gain = old_rate - new_rate if name == "cancellations" else new_rate - old_rate
    var = new_var + old_var
    enough = min(new_units, old_units) >= MIN_UNITS
    guard = name in GUARDS
    margin = MARGIN_PER_POINT[name] * margin_points if guard else 0.0
    low, high = interval(gain, var, TAU[name], ALPHA)
    # Any one of the three guards can stop, so each gets a third of the error allowance.
    stop_high = interval(gain, var, TAU[name], ALPHA / len(GUARDS))[1]
    if not enough:
        state = "open"
    elif guard and stop_high < -margin:
        state = "harm"
    elif guard:
        state = "safe" if low > -margin else "open"
    else:
        state = "better" if low > 0 else "worse" if high < 0 else "open"
    return {
        "new": new_rate if new_units else None, "old": old_rate if old_units else None,
        "diff": gain, "low": low, "high": high, "margin": margin, "state": state,
        "units_new": new_units, "units_old": old_units, "var": var, "guard": guard,
    }


def _factor(name: str, m: dict, gain: float) -> float | None:
    """How many times today's users would settle this guard, if the difference were `gain`."""

    def settled(k: float) -> bool:
        low = interval(gain, m["var"] / k, TAU[name], ALPHA)[0]
        high = interval(gain, m["var"] / k, TAU[name], ALPHA / len(GUARDS))[1]
        return low > -m["margin"] or high < -m["margin"]

    floor = max(1.0, MIN_UNITS / max(min(m["units_new"], m["units_old"]), 1))
    if settled(floor):
        return floor
    top = 1e4
    if not settled(top):
        return None
    bottom = floor
    for _ in range(50):
        middle = math.sqrt(bottom * top)
        bottom, top = (bottom, middle) if settled(middle) else (middle, top)
    return top


def _look(new: Arm, old: Arm, share: int, margin_points: int) -> tuple[str, str | None, dict, dict]:
    split = split_check(new.users, old.users, share)
    metrics = {n: _metric(n, new, old, margin_points) for n in (*GUARDS, "trials", "first_payments")}
    harmed = [n for n in GUARDS if metrics[n]["state"] == "harm"]
    if not split["ok"]:
        return "wait", "split", split, metrics
    if harmed:
        return "stop", min(harmed, key=lambda n: metrics[n]["diff"] / metrics[n]["margin"]), split, metrics
    if all(metrics[n]["state"] == "safe" for n in GUARDS):
        return "go", None, split, metrics
    return "wait", None, split, metrics


def decide(series: list[tuple[Arm, Arm]], share: int, margin: int) -> dict:
    """`series` holds the running totals (new version, old version) for day 1 up to today.

    Every day is judged in order and the first stop or go stands.
    """
    decided_on = None
    for day, (new, old) in enumerate(series, 1):
        verdict, blocker, split, metrics = _look(new, old, share, margin)
        if verdict != "wait":
            decided_on, first = day, (verdict, blocker)
            break
    new, old = series[-1]
    verdict, blocker, split, metrics = _look(new, old, share, margin)
    if decided_on and split["ok"]:
        verdict, blocker = first
    else:
        decided_on = None
    more = None
    if verdict == "wait" and blocker is None:
        open_guards = {n: metrics[n] for n in GUARDS if metrics[n]["state"] != "safe"}
        assumed = {n: m["units_new"] < STEADY_UNITS for n, m in open_guards.items()}
        needed = {n: _factor(n, m, 0.0 if assumed[n] else m["diff"]) for n, m in open_guards.items()}
        blocker = max(needed, key=lambda n: math.inf if needed[n] is None else needed[n])
        more = {**_more(series, blocker, metrics[blocker], needed[blocker]), "if_equal": assumed[blocker]}
    return {"verdict": verdict, "blocker": blocker, "decided_on": decided_on, "split": split,
            "metrics": metrics, "more": more}


def _more(series: list, name: str, m: dict, factor: float | None) -> dict:
    if factor is None:
        return {"metric": name, "units": None, "days": None}
    units = math.ceil(max(m["units_new"] * (factor - 1), MIN_UNITS - m["units_new"], 1))
    if name == "renewals":
        # Renewals start arriving late, but a monthly plan brings about a thirtieth of subscribers due each day.
        rate = series[-1][0].subs / 30
    else:
        back = min(3, len(series) - 1)
        rate = (m["units_new"] - _values(name, series[-1 - back][0])[2]) / back if back else 0
    return {"metric": name, "units": units, "days": math.ceil(units / rate) if rate > 0 else None}

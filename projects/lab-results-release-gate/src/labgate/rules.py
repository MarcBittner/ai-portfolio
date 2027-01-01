"""Use it, stop it, or a person must look. The file is never changed."""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field

from . import units
from .files import Contract
from .generator import Feed, fingerprint

# A thousandfold change is three steps on this scale. Anything near it is no repeatability problem.
JUMP = 2.5
AMOUNTS = {-3: "millimolar", -6: "micromolar", -9: "nanomolar", -12: "picomolar", -15: "femtomolar"}


@dataclass(frozen=True)
class Limits:
    control_sds: float
    repeat_sds: float


@dataclass
class Finding:
    test: str
    verdict: str  # use | stop | person
    reason: str
    sentence: str
    checks: dict[str, tuple[bool, str]]
    allowed: float = 0.0
    control_mean: float = 0.0
    control_today: float | None = None
    control_runs: list[float] = field(default_factory=list)
    factor: int | None = None
    question: str = ""
    converted: bool = False
    new_series: bool = False
    unit_seen: str = ""


def _p(value: float, code: str) -> float:
    return -math.log10(units.to_molar(value, code))


def _finish(found: Finding, feed: Feed, contract: Contract) -> Finding:
    for name in contract.checks:
        found.checks.setdefault(name, (False, "could not be decided"))
    found.checks = {name: found.checks[name] for name in contract.checks}
    return found


def judge(feed: Feed, contract: Contract, limits: Limits) -> Finding:
    name = contract.name
    sd = statistics.stdev(feed.control_runs)
    base = {
        "test": feed.test,
        "allowed": limits.control_sds * sd,
        "control_mean": statistics.fmean(feed.control_runs),
        "control_runs": list(feed.control_runs),
    }
    spellings = sorted({r.unit for r in feed.rows})
    base["unit_seen"] = ", ".join(spellings)
    codes = {s: units.ucum(s) for s in spellings}
    new_file = fingerprint(feed.rows) not in feed.loaded
    checks = {"new-file": (new_file, "not seen before" if new_file else "the same results are already loaded")}

    unknown = [s for s, code in codes.items() if code is None]
    if unknown:
        checks["unit"] = (False, f"unknown spelling {', '.join(unknown)}")
        return _finish(Finding(**base, verdict="person", reason="spelling", checks=checks,
                               sentence=f"{name}: the unit {', '.join(unknown)} is not one we know.",
                               question=f"{name}: which unit does '{', '.join(unknown)}' stand for?"), feed, contract)
    if any(not units.is_amount(code) for code in codes.values()):
        checks["unit"] = (False, "a weight per volume cannot be converted")
        return _finish(Finding(**base, verdict="stop", reason="weight", checks=checks,
                               sentence=f"{name}: the values are a weight per volume ({base['unit_seen']}).",
                               question=f"{name}: the file gives {base['unit_seen']}. We cannot convert this without "
                                        "each compound's molecular weight. Please resend in nanomolar."), feed, contract)
    checks["unit"] = (True, f"read as {', '.join(sorted(set(codes.values())))}")
    base["converted"] = any(code != contract.unit for code in codes.values())

    today = {r.compound: _p(r.value, codes[r.unit]) for r in feed.rows}
    control = today.get(contract.control)
    shift = None if control is None else control - base["control_mean"]
    base["control_today"] = control
    shifts = [today[c] - before for c, before in feed.previous.items() if c in today]
    jumped = [s for s in shifts if abs(s) >= JUMP]
    steady = [s for s in shifts if abs(s) < JUMP]
    control_jumped = shift is not None and abs(shift) >= JUMP
    new = [p for c, p in today.items() if c not in feed.previous and c != contract.control]
    base["new_series"] = bool(new and feed.previous) and statistics.median(new) - statistics.median(feed.previous.values()) > 2

    control_ok = shift is not None and abs(shift) <= base["allowed"]
    if shift is None:
        checks["control"] = (False, "the control compound is not in the file")
    else:
        checks["control"] = (control_ok, f"{abs(shift):.2f} steps from usual, {base['allowed']:.2f} allowed")

    # Standard error of a median of differences between two single measurements.
    wobble = limits.repeat_sds * sd * math.sqrt(2) * 1.25 / math.sqrt(max(len(steady), 1))
    middle = statistics.median(steady) if steady else 0.0
    repeats_ok = bool(shifts) and not jumped and abs(middle) <= wobble
    if not shifts:
        checks["repeats"] = (False, "no compound was measured before")
    else:
        detail = f"{len(jumped)} of {len(shifts)} moved about a thousandfold" if jumped else (
            f"middle move {abs(middle):.2f} steps, {wobble:.2f} allowed")
        checks["repeats"] = (repeats_ok, detail)

    if len(jumped) >= 2 or (control_jumped and jumped):
        step = 3 * round(statistics.median(jumped) / 3) or int(math.copysign(3, statistics.median(jumped)))
        label = -9 if contract.unit == "nmol/L" else -6
        real, shown = AMOUNTS.get(label + step, "another unit"), AMOUNTS[label]
        part = len(jumped) < 0.8 * len(shifts)
        words = (f"part of the values are in {real}" if part else f"the values are in {real}") + \
            f" and the label still says {shown}"
        question = (
            f"{name}: {len(jumped)} of {len(shifts)} compounds measured before moved about {10 ** abs(step):,}-fold"
            + (f", and so did the control compound {contract.control}" if control_jumped else "")
            + f". Are {'some of ' if part else ''}these values in {real} while the column says {shown}? "
            "Please confirm or resend. We hold them until you do."
        )
        return _finish(Finding(**base, verdict="stop", reason="unit", factor=10 ** abs(step), checks=checks,
                               sentence=f"{name}: {words}.", question=question), feed, contract)

    if not new_file:
        return _finish(Finding(**base, verdict="stop", reason="twice", checks=checks,
                               sentence=f"{name}: these results were already loaded.",
                               question=f"{name}: this file repeats results we already have. "
                                        "Was a newer run meant to be sent?"), feed, contract)
    if shift is None:
        return _finish(Finding(**base, verdict="person", reason="control-missing", checks=checks,
                               sentence=f"{name}: the control compound is missing, so nothing proves the run.",
                               question=f"{name}: the control compound {contract.control} is not in the file. "
                                        "Was it measured? Please send its result."), feed, contract)
    if not control_ok:
        lot = repeats_ok
        return _finish(Finding(**base, verdict="person", reason="control", checks=checks,
                               sentence=f"{name}: the control compound moved" +
                                        (", while compounds measured before did not." if lot else "."),
                               question=f"{name}: the control compound {contract.control} is {abs(shift):.2f} steps "
                                        "from its last 20 runs. Did its lot, or anything in the method, change?"),
                       feed, contract)
    if not repeats_ok:
        return _finish(Finding(**base, verdict="person", reason="repeats", checks=checks,
                               sentence=f"{name}: compounds measured before do not agree with their earlier results.",
                               question=f"{name}: compounds measured before came out differently this time. "
                                        "Did anything in the run change?"), feed, contract)
    return _finish(Finding(**base, verdict="use", reason="ok", checks=checks, sentence=f"{name}: use it."),
                   feed, contract)

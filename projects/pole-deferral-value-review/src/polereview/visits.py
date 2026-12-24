"""Say which field measurement settles a pole, and at what value."""
from dataclasses import replace
from math import ceil, floor

from .strength import INPUTS, Pole, Ranges, _corner, break_even, factor

WORDS = {
    "circ": ("the circumference at the ground line", "inches", 0.1),
    "shell": ("the sound shell at the ground line", "inches", 0.1),
    "span": ("both spans, and take the average", "ft", 1),
    "angle": ("the line angle", "degrees", 0.1),
    "tension": ("the conductor tension", "lb", 10),
    "cable": ("the diameter of the cables of others", "inches", 0.1),
}


def _round(value: float, step: float, up: bool) -> float:
    return round((ceil(value / step - 1e-9) if up else floor(value / step + 1e-9)) * step, 1)


def _number(value: float) -> str:
    return f"{value:,.1f}".removesuffix(".0") if value >= 100 else f"{value:.1f}"


def _matters(p: Pole, ranges: Ranges, name: str) -> bool:
    low, high = ranges[name]
    worst = _corner(p, ranges, False)
    return low != high and factor(p, replace(worst, **{name: low})) != factor(p, replace(worst, **{name: high}))


def plan_visit(p: Pole, ranges: Ranges, unmeasured: list[str]) -> dict:
    options = []
    for name in unmeasured:
        if not _matters(p, ranges, name):
            continue
        low, high = ranges[name]
        good, bad = (high, low) if INPUTS[name] > 0 else (low, high)
        keep_at, replace_at = break_even(p, ranges, name)
        settled = (abs(good - keep_at) if keep_at is not None else 0) + \
                  (abs(replace_at - bad) if replace_at is not None else 0)
        options.append({"input": name, "keep_at": keep_at, "replace_at": replace_at,
                        "settled_share": settled / (high - low)})
    options.sort(key=lambda o: -o["settled_share"])
    first = options[0]
    others = [WORDS[o["input"]][0] for o in options[1:]]
    return {**first, "text": instruction(first, others), "others": [o["input"] for o in options[1:]],
            "unit": WORDS[first["input"]][1]}


def instruction(o: dict, others: list[str]) -> str:
    what, unit, step = WORDS[o["input"]]
    more_is_safe = INPUTS[o["input"]] > 0
    safe, weak = ("or more", "less than") if more_is_safe else ("or less", "more than")
    also = f"also measure {others[0]}" if others else "ask an engineer"
    keep = None if o["keep_at"] is None else _round(o["keep_at"], step, more_is_safe)
    fail = None if o["replace_at"] is None else _round(o["replace_at"], step, not more_is_safe)
    if keep is None and fail is None:
        return f"measure {what}" + (f" and {others[0]}" if others else "") + ". One measurement alone cannot settle it."
    if fail is None:
        return f"measure {what}. {_number(keep)} {unit} {safe}: keep. Otherwise {also}."
    if keep is None:
        return f"measure {what}. {weak.capitalize()} {_number(fail)} {unit}: replace. Otherwise {also}."
    if abs(o["keep_at"] - o["replace_at"]) < 1e-6:
        return f"measure {what}. {_number(keep)} {unit} {safe}: keep. {'Less' if more_is_safe else 'More'}: replace."
    return (f"measure {what}. {_number(keep)} {unit} {safe}: keep. {weak.capitalize()} {_number(fail)}: replace. "
            f"In between: {also}.")

"""The model may word a case; this module decides whether that wording may be shown."""

from __future__ import annotations

import re

from .data import PERIOD_DAYS
from .rules import LATE_WASTE_MINUTES

SYSTEM = (
    "You write notes for a hospital pharmacy reviewer. Rewrite the draft in clear plain English, "
    "three sentences at most. Keep the clinician id and every number exactly as written, in digits. "
    "Add no new number. Do not accuse anyone or guess at a cause."
)
CHECKS = {
    "subject": "names this clinician and no other",
    "grounded": "every number matches a computed figure of the same type",
    "complete": "states the headline figure of every rule that fired",
    "neutral": "no accusation or guessed cause",
}
_ID = re.compile(r"\bRN-\d+\b", re.I)
_NUM = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(\s*(?:%|percent\b|x\b|times\b|-?fold\b))?", re.I)
_WORDS = ["zero", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
_VALUES = [0, *range(2, 13)]
_ACCUSE = re.compile(
    r"\b(divert\w*|diversion|stole\w*|steal\w*|theft|thief|guilty|abus\w+|addict\w*|fraud\w*|"
    r"misconduct|tamper\w*|falsif\w+|impair\w+|dishonest\w*|suspicious(ly)?|deliberate\w*)\b",
    re.I,
)


def headline(case: dict) -> dict[str, tuple[str, float]]:
    """rule -> (type, value) that an explanation must state."""
    return {
        k: v for k, v in {
            "unaccounted": ("count", case["unaccounted"]),
            "override": ("percent", case["override_pct"]),
            "late_waste": ("count", case["late_wastes"]),
            "after_discharge": ("count", case["after_discharge"]),
        }.items() if k in case["rules"]
    }


def allowed(case: dict) -> dict[str, set[float]]:
    counts = ("dispenses", "unaccounted", "overrides", "late_wastes", "after_discharge", "peers",
              "peer_dispenses", "peer_late_wastes", "peer_unaccounted")
    return {
        "count": {float(case[k]) for k in counts} | {float(PERIOD_DAYS), float(LATE_WASTE_MINUTES)},
        "percent": {float(case["override_pct"]), float(case["peer_override_pct"])},
        "ratio": {float(case["override_ratio"])},
    }


def sentences(case: dict) -> list[str]:
    out = []
    if "unaccounted" in case["rules"]:
        out.append(
            f"{case['unaccounted']} doses have no administration, waste or return record "
            f"(unit peer median: {case['peer_unaccounted']})."
        )
    if "after_discharge" in case["rules"]:
        out.append(f"{case['after_discharge']} dispenses were for a patient who had already been discharged.")
    if "late_waste" in case["rules"]:
        out.append(
            f"{case['late_wastes']} wastes were recorded more than {LATE_WASTE_MINUTES} minutes after "
            f"dispensing (unit peer median: {case['peer_late_wastes']})."
        )
    if "override" in case["rules"]:
        out.append(
            f"The override rate is {case['override_pct']}%, which is {case['override_ratio']} times the "
            f"unit peer median of {case['peer_override_pct']}%."
        )
    return out


def template(case: dict) -> str:
    lead = (
        f"{case['clinician']} ({case['unit']}) made {case['dispenses']} controlled-substance dispenses "
        f"in {PERIOD_DAYS} days."
    )
    if not case["rules"]:
        return f"{lead} No rule fired, so there is nothing to review."
    return " ".join([lead, *sentences(case), "A pharmacist should review the underlying records."])


def _numbers(text: str) -> list[tuple[str, float]]:
    text = _ID.sub(" ", text)
    for word, value in zip(_WORDS, _VALUES, strict=True):
        text = re.sub(rf"\b{word}\b", str(value), text, flags=re.I)
    out = []
    for num, suffix in _NUM.findall(text):
        s = suffix.strip().lower()
        kind = "percent" if s in ("%", "percent") else "ratio" if s else "count"
        out.append((kind, float(num)))
    return out


def check(text: str, case: dict) -> dict:
    """Score one explanation against the case. All four checks must pass for it to be shown."""
    found = _numbers(text)
    ok = allowed(case)
    problems: dict[str, str] = {}
    ids = {i.upper() for i in _ID.findall(text)}
    if ids != {case["clinician"]}:
        problems["subject"] = f"expected {case['clinician']}, found {', '.join(sorted(ids)) or 'no id'}"
    bad = [f"{v:g}{'%' if k == 'percent' else ' times' if k == 'ratio' else ''}"
           for k, v in found if v not in ok[k]]
    if bad:
        problems["grounded"] = "not a computed figure: " + ", ".join(bad)
    missing = [rule for rule, fact in headline(case).items() if fact not in found]
    if missing:
        problems["complete"] = "headline figure missing for: " + ", ".join(missing).replace("_", " ")
    accused = _ACCUSE.search(text)
    if accused:
        problems["neutral"] = f'accusing or speculative wording: "{accused.group(0)}"'
    return {
        "passed": not problems,
        "checks": [{"name": n, "rule": d, "ok": n not in problems, "detail": problems.get(n, "")}
                   for n, d in CHECKS.items()],
    }


def tidy(text: str) -> str:
    """Drop a trailing sentence cut off by the token limit."""
    text = text.strip()
    if text.endswith((".", "!")):
        return text
    cut = max(text.rfind(". "), text.rfind("! "))
    return text[: cut + 1] if cut > 0 else text

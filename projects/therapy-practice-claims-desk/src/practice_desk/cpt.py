"""Psychotherapy procedure codes decided from timed minutes. A model is never asked for a code."""
from __future__ import annotations

from dataclasses import dataclass

FEES_CENTS = {"90832": 9800, "90834": 13200, "90837": 17600, "90839": 21000, "90840": 9800, "90785": 2400}

TITLES = {
    "90832": "Psychotherapy, 30 minutes",
    "90834": "Psychotherapy, 45 minutes",
    "90837": "Psychotherapy, 60 minutes",
    "90839": "Crisis psychotherapy, first 60 minutes",
    "90840": "Crisis psychotherapy, each additional 30 minutes",
    "90785": "Interactive complexity (add-on)",
}

RULES = [
    {"code": "90832", "from": 16, "to": 37, "rule": "16 to 37 minutes with the patient"},
    {"code": "90834", "from": 38, "to": 52, "rule": "38 to 52 minutes"},
    {"code": "90837", "from": 53, "to": None, "rule": "53 minutes or more"},
    {"code": "90839", "from": 30, "to": 74, "rule": "crisis, 30 to 74 minutes"},
    {"code": "90840", "from": 75, "to": None, "rule": "crisis, one unit per further 30 minutes (75 to 104 is one, 105 is two)"},
    {"code": "90785", "from": None, "to": None, "rule": "add-on only with 90832, 90834 or 90837, and only when the clinician records a documented reason"},
]


@dataclass
class Decision:
    billable: bool
    lines: list[dict]
    reason: str

    def as_dict(self) -> dict:
        return {"billable": self.billable, "lines": self.lines, "reason": self.reason,
                "total_cents": sum(x["charge_cents"] for x in self.lines)}


def line(code: str, units: int = 1) -> dict:
    return {"cpt": code, "title": TITLES[code], "units": units, "charge_cents": FEES_CENTS[code] * units}


def decide(minutes: int, crisis: bool = False, interactive: bool = False) -> Decision:
    if minutes < 16:
        return Decision(False, [], f"{minutes} min is under the 16-minute floor, nothing to bill")
    if crisis:
        if minutes < 30:
            return Decision(False, [], f"crisis codes start at 30 minutes; {minutes} min is below it")
        lines = [line("90839")]
        why = "crisis session, 90839 covers 30 to 74 minutes"
        if minutes >= 75:
            units = (minutes - 45) // 30
            lines.append(line("90840", units))
            why = f"crisis session of {minutes} min: 90839 plus {units} x 90840"
        return Decision(True, lines, why)
    code = "90832" if minutes <= 37 else "90834" if minutes <= 52 else "90837"
    lines = [line(code)]
    why = f"{minutes} min falls in the {code} band"
    if interactive:
        lines.append(line("90785"))
        why += "; 90785 added because interactive complexity was documented"
    return Decision(True, lines, why)

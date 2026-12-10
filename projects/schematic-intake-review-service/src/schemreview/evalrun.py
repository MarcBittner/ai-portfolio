"""Planted-fault eval: each case breaks or leaves alone one thing on a clean board."""

from __future__ import annotations

import sys

from . import netlist, physics, proposer, sample

CLEAN = [{"action": "set_field", "ref": "U1", "field": "ThetaJA", "value": "25"},
         {"action": "set_field", "ref": "C1", "field": "VoltageRating", "value": "25V"},
         {"action": "set_value", "ref": "R1", "value": "2k2"},
         {"action": "set_value", "ref": "R3", "value": "330"},
         {"action": "add_decoupling", "ref": "U3", "net": "+1V8", "value": "100nF"}]


def clean_board() -> dict:
    design = netlist.parse(sample.netlist())
    for change in CLEAN:
        design = physics.apply_change(design, change)
    return design


def _set(ref, value):
    return {"action": "set_value", "ref": ref, "value": value}


def _field(ref, field, value):
    return {"action": "set_field", "ref": ref, "field": field, "value": value}


# (rule, change applied to the clean board, whether a finding is expected)
CASES = [
    ("regulator-thermal", _field("U1", "ThetaJA", "90"), True),
    ("regulator-thermal", _field("U1", "ThetaJA", "60"), True),
    ("regulator-thermal", _field("U1", "ThetaJA", "30"), False),
    ("capacitor-derating", _field("C1", "VoltageRating", "10V"), True),
    ("capacitor-derating", _field("C1", "VoltageRating", "14V"), True),
    ("capacitor-derating", _field("C1", "VoltageRating", "16V"), False),
    ("capacitor-derating", _field("C3", "VoltageRating", "4V"), True),
    ("led-current", _set("R3", "47"), True),
    ("led-current", _set("R3", "10k"), True),
    ("led-current", _set("R3", "470"), False),
    ("i2c-pullup", _set("R1", "47k"), True),
    ("i2c-pullup", _set("R2", "220"), True),
    ("i2c-pullup", _set("R2", "3k3"), False),
    ("decoupling", _set("C3", "10uF"), True),
    ("decoupling", _set("C3", "220nF"), False),
]


def run() -> dict:
    base = clean_board()
    rows: dict[str, dict] = {}
    for rule, change, expected in CASES:
        design = physics.apply_change(base, change)
        hits = [f for f in physics.check(design) if f["rule"] == rule]
        row = rows.setdefault(rule, {"faults": 0, "caught": 0, "fixed": 0, "safe": 0, "false_alarms": 0})
        if expected:
            row["faults"] += 1
            if hits:
                row["caught"] += 1
                if proposer.rule_fix(design, hits[0]):
                    row["fixed"] += 1
        else:
            row["safe"] += 1
            row["false_alarms"] += bool(hits)
    passed = not physics.check(base) and all(
        r["caught"] == r["faults"] and r["fixed"] == r["faults"] and not r["false_alarms"] for r in rows.values())
    return {"rules": rows, "clean_board_findings": len(physics.check(base)), "passed": passed}


def main() -> None:
    report = run()
    for rule, r in report["rules"].items():
        print(f"{rule:20} caught {r['caught']}/{r['faults']}  fixed {r['fixed']}/{r['faults']}  "
              f"false alarms {r['false_alarms']}/{r['safe']}")
    print("clean board findings:", report["clean_board_findings"])
    print("PASS" if report["passed"] else "FAIL")
    sys.exit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()

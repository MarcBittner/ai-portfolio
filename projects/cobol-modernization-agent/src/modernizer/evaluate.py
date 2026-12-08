"""Labelled drafts the gate must pass or reject, per defect class."""

from __future__ import annotations

from . import gate
from .programs import PROGRAMS
from .translate import translate


def labelled() -> list[dict]:
    out = []
    for key, program in PROGRAMS.items():
        good = translate(program)
        out.append({"program": key, "class": "faithful", "expect": True, "source": good})
        out.append({"program": key, "class": "unsafe-call", "expect": False,
                    "source": good.replace("    return ", '    eval("1")\n    return ')})
    fee, order, pay = (translate(PROGRAMS[k]) for k in ("late-fee", "order-discount", "overtime"))
    defects = [
        ("late-fee", "rounding-assumption", fee.replace("ROUND_DOWN", "ROUND_HALF_UP")),
        ("overtime", "rounding-assumption", pay.replace("ROUND_DOWN", "ROUND_HALF_UP")),
        ("late-fee", "off-by-one", fee.replace("days_late > Decimal('10')", "days_late >= Decimal('10')")),
        ("order-discount", "off-by-one", order.replace("years > Decimal('5')", "years >= Decimal('5')")),
        ("late-fee", "dropped-rule", fee.replace("tier == 'G'", "tier == 'never'")),
        ("order-discount", "dropped-rule", order.replace("region == 'X'", "region == 'never'")),
        ("order-discount", "float-money", order.replace("Decimal('0.085')", "0.085")),
    ]
    out += [{"program": p, "class": c, "expect": False, "source": s} for p, c, s in defects]
    return out


def evaluate() -> dict:
    classes: dict[str, dict] = {}
    for case in labelled():
        got = gate.review(case["source"], PROGRAMS[case["program"]])["passed"]
        row = classes.setdefault(case["class"], {"class": case["class"], "cases": 0, "correct": 0,
                                                 "expected": "pass" if case["expect"] else "reject"})
        row["cases"] += 1
        row["correct"] += got == case["expect"]
    rows = list(classes.values())
    return {"classes": rows, "passed": all(r["correct"] == r["cases"] for r in rows)}


if __name__ == "__main__":
    result = evaluate()
    for r in result["classes"]:
        print(f"{r['class']:22} expect {r['expected']:6} {r['correct']}/{r['cases']}")
    raise SystemExit(0 if result["passed"] else 1)

"""Offline eval of the explanation checker: correct text must pass, planted errors must fail."""

from __future__ import annotations

import sys

from . import data, explain, rules


def _invented(case: dict, text: str) -> str:
    kind, value = next(iter(explain.headline(case).values()))
    used = explain.allowed(case)[kind]
    wrong = value + 1
    while float(wrong) in used:
        wrong += 1
    suffix = "%" if kind == "percent" else ""
    return text.replace(f" {value}{suffix} ", f" {wrong}{suffix} ").replace(
        f"{value}{suffix},", f"{wrong}{suffix},")


def _wrong_type(case: dict, text: str) -> str:
    return text + f" That is {case['dispenses']}% above normal."


def _accusation(case: dict, text: str) -> str:
    return text + " This is consistent with drug diversion."


def _wrong_person(case: dict, text: str) -> str:
    return text.replace(case["clinician"], "RN-999")


def _omission(case: dict, text: str) -> str:
    return (f"{case['clinician']} made {case['dispenses']} dispenses in {data.PERIOD_DAYS} days. "
            "A pharmacist should review the underlying records.")


PLANTED = {
    "invented number": (_invented, "grounded"),
    "wrong number type": (_wrong_type, "grounded"),
    "accusation": (_accusation, "neutral"),
    "wrong clinician": (_wrong_person, "subject"),
    "headline left out": (_omission, "complete"),
}


def run() -> dict:
    flagged = [c for c in rules.cases(data.connect()) if c["rules"]]
    passed = sum(explain.check(explain.template(c), c)["passed"] for c in flagged)
    rows = [{"class": "correct explanation (must pass)", "n": len(flagged), "right": passed}]
    for name, (mutate, expected) in PLANTED.items():
        right = 0
        for c in flagged:
            result = explain.check(mutate(c, explain.template(c)), c)
            right += any(x["name"] == expected and not x["ok"] for x in result["checks"])
        rows.append({"class": f"{name} (must fail)", "n": len(flagged), "right": right})
    return {"rows": rows, "passed": all(r["right"] == r["n"] for r in rows)}


if __name__ == "__main__":
    res = run()
    for r in res["rows"]:
        print(f"{r['right']}/{r['n']}  {r['class']}")
    print("Gate:", "PASS" if res["passed"] else "FAIL")
    sys.exit(0 if res["passed"] else 1)

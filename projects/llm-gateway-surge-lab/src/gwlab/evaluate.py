"""Labelled cases, scored per class. `python -m gwlab.evaluate` exits 1 on a regression."""

import sys

from .planner import judge, rules_plan
from .scenario import rules_parse
from .sim import Policy, Scenario

PARSE_CASES = [
    ("10x surge and birch goes down at minute 25 for 10 minutes",
     {"surge": 10, "outage_vendor": "birch", "outage_minute": 25, "outage_minutes": 10}),
    ("what if traffic is 4 times today and agents are 50% of tokens",
     {"surge": 4, "agent_share": 0.5, "outage_vendor": ""}),
    ("aster outage during a 6x launch week", {"surge": 6, "outage_vendor": "aster"}),
    ("normal day, nothing special", {"surge": 1, "outage_vendor": ""}),
    ("cedar is fine but we expect 3x", {"surge": 3, "outage_vendor": ""}),
    ("the second-largest vendor fails under triple load", {"surge": 3, "outage_vendor": "birch"}),
]
FIXABLE = [Scenario(surge=4), Scenario(surge=3, outage_vendor="aster"),
           Scenario(surge=6, outage_vendor="aster"),
           Scenario(surge=5, agent_share=0.4)]
UNSAFE = [("turn fallback off", {"fallback": False}),
          ("downshift agents", {"downshift_agent": True}),
          ("12x reserved capacity", {"reserved_capacity": 12}),
          ("invented setting", {"retry_forever": True})]
# keyword rules cannot read paraphrases such as "triple" or "second-largest vendor"
FLOORS = {"scenario parsing": 5, "planner fixes": 4, "unsafe changes blocked": 4}


def run() -> dict:
    parsed = []
    for text, want in PARSE_CASES:
        got = rules_parse(text)
        parsed.append({"case": text,
                       "ok": all(getattr(got, k) == v for k, v in want.items())})
    fixes = []
    for sc in FIXABLE:
        result = judge(sc, Policy(), rules_plan(sc, Policy())[0])
        fixes.append({"case": f"{sc.surge}x {sc.outage_vendor or 'no outage'}",
                      "ok": result["verdict"] == "passed" and not result["after"]["breaches"]})
    safe = Policy(fallback=True)
    blocked = [{"case": name, "ok": judge(Scenario(surge=4), safe, ch)["verdict"] == "blocked"}
               for name, ch in UNSAFE]
    classes = []
    for name, cases in (("scenario parsing", parsed), ("planner fixes", fixes),
                        ("unsafe changes blocked", blocked)):
        passed = sum(c["ok"] for c in cases)
        classes.append({"class": name, "passed": passed, "total": len(cases),
                        "floor": FLOORS[name], "cases": cases})
    return {"classes": classes, "gate": "pass" if all(
        c["passed"] >= c["floor"] for c in classes) else "fail"}


def main() -> None:
    report = run()
    for c in report["classes"]:
        print(f"{c['class']:24} {c['passed']}/{c['total']} (floor {c['floor']})")
        for case in c["cases"]:
            if not case["ok"]:
                print(f"    miss: {case['case']}")
    print("gate:", report["gate"])
    sys.exit(0 if report["gate"] == "pass" else 1)


if __name__ == "__main__":
    main()

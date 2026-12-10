from radoncall.diagnose import diagnose
from radoncall.incidents import BY_ID, INCIDENTS
from radoncall.review import blaming_example, check, template

BAD_DRAFTS = [
    ("patient identifier", "No patient identifiers", " Patient MRN4471902 was affected."),
    ("blames a person", "Blameless: about the system, not a person", " This was human error."),
    ("invented figure", "No invented figures", " Cost was 90000 dollars."),
    ("unknown event", "Cites the timeline", " See [E99]."),
]


def evaluate() -> dict:
    rows = [{"case": f"{i.id} diagnosis", "expected": i.truth, "got": diagnose(i)["cause"]} for i in INCIDENTS]
    inc = BY_ID["INC-1"]
    good = all(c["passed"] for c in check(inc, template(inc)))
    rows.append({"case": "clean review", "expected": "filed", "got": "filed" if good else "blocked"})
    for name, rule, extra in BAD_DRAFTS:
        failed = {c["rule"] for c in check(inc, template(inc) + extra) if not c["passed"]}
        rows.append({"case": f"review: {name}", "expected": "blocked", "got": "blocked" if rule in failed else "filed"})
    bad = all(c["passed"] for c in check(inc, blaming_example(inc)))
    rows.append({"case": "review: blaming draft", "expected": "blocked", "got": "filed" if bad else "blocked"})
    for r in rows:
        r["ok"] = r["expected"] == r["got"]
    passed = sum(r["ok"] for r in rows)
    return {"rows": rows, "passed": passed, "total": len(rows), "gate": "pass" if passed == len(rows) else "fail"}


if __name__ == "__main__":
    report = evaluate()
    for row in report["rows"]:
        print(f"{'ok  ' if row['ok'] else 'FAIL'} {row['case']}: expected {row['expected']}, got {row['got']}")
    print(f"gate {report['gate']} {report['passed']}/{report['total']}")
    raise SystemExit(report["gate"] != "pass")

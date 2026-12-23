"""The definition of done: what a detection must pass before it ships."""

import sys
from pathlib import Path

from . import engine, events

SCHEMA = {
    "@timestamp", "event.category", "event.action", "event.outcome", "host.name", "user.name", "source.ip",
    "destination.ip", "destination.port", "process.name", "process.parent.name", "process.command_line",
    "target.process.name", "file.path", "url.domain", "cloud.provider",
}
VENDOR_HINTS = {
    "CommandLine": "process.command_line", "Image": "process.name", "ParentImage": "process.parent.name",
    "TargetImage": "target.process.name", "IpAddress": "source.ip", "TargetUserName": "user.name",
    "eventName": "event.action", "Computer": "host.name",
}
BASELINE_LIMIT = 0
# A parser release that renames a field: nothing errors, rules just stop matching.
DRIFT = {"process.command_line": "process.cmdline"}


def _fields(rule: dict) -> list[str]:
    names = [str(k).split("|")[0] for n, sel in rule["detection"].items() if n != "condition" for k in sel]
    spec = rule.get("correlation") or {}
    names += list(spec.get("group-by") or []) + [s["distinct"] for s in spec.get("stages") or [] if "distinct" in s]
    if rule.get("novelty"):
        names.append(rule["novelty"].get("field"))
    return sorted({str(n) for n in names})


def techniques(rule: dict) -> list[str]:
    return [str(t)[7:].upper() for t in rule.get("tags") or [] if str(t).lower().startswith("attack.t")]


def _check(name: str, problems: list[str], ok: str) -> dict:
    return {"name": name, "passed": not problems, "detail": "; ".join(problems) or ok}


def _run_tests(rule: dict) -> list[dict]:
    results = []
    for case in list(rule.get("tests") or [])[:12]:
        rows = []
        for index, event in enumerate(list(case.get("events") or [])[:30]):
            rows.append({"@timestamp": f"2026-03-09T10:00:{index:02d}Z", **event, "id": f"t{index}"})
        before = list(case.get("baseline") or [])[:30]
        expected = case.get("expect") == "alert"
        actual = bool(engine.run(rule, rows, before))
        results.append({"name": str(case.get("name", "unnamed")), "kind": "positive" if expected else "negative",
                        "events": len(rows), "expected": "alert" if expected else "quiet",
                        "actual": "alert" if actual else "quiet", "passed": actual == expected})
    return results


def evaluate(text: str, drift: bool = False) -> dict:
    """Run every check on one rule file, then replay the day against it."""
    rule = engine.load_rule(text)
    try:
        return _evaluate(rule, drift)
    except engine.RuleError:
        raise
    except Exception as exc:
        raise engine.RuleError(f"cannot read this rule: {type(exc).__name__}: {exc}") from exc


def _evaluate(rule: dict, drift: bool) -> dict:
    docs = [f"missing '{k}'" for k in ("title", "description", "threat", "falsepositives", "tuning")
            if not rule.get(k)]
    if not techniques(rule):
        docs.append("no ATT&CK technique tag such as attack.t1059.001")
    if len(rule.get("response") or []) < 2:
        docs.append("response guidance needs at least 2 steps")
    unknown = [f"'{f}' is not a normalized field" + (f" (use {VENDOR_HINTS[f]})" if f in VENDOR_HINTS else "")
               for f in _fields(rule) if f not in SCHEMA]
    tests = _run_tests(rule)
    kinds = {t["kind"] for t in tests}
    test_problems = [f"no {k} test case" for k in ("positive", "negative") if k not in kinds]
    test_problems += [f"'{t['name']}' expected {t['expected']}, got {t['actual']}" for t in tests
                      if not t["passed"]]
    noise = engine.run(rule, events.baseline(), events.baseline())

    day, attack_ids = events.replay_day()
    if drift:
        day = [{DRIFT.get(k, k): v for k, v in row.items()} for row in day]
    alerts = engine.run(rule, day, events.baseline())
    for alert in alerts:
        alert["truth"] = "attack" if attack_ids & set(alert["events"]) else "benign"
    absent = [f for f in _fields(rule) if f in SCHEMA and not any(f in row for row in day)]

    checks = [
        _check("Documented use case", docs, "need, threat, ATT&CK tag, tuning and response guidance present"),
        _check("Normalized fields only", unknown, "every field is in the schema"),
        _check("Positive and negative tests", test_problems, f"{len(tests)} of {len(tests)} cases pass"),
        _check("Quiet on the baseline week",
               [f"{len(noise)} alerts on a week with no attack"] if len(noise) > BASELINE_LIMIT else [],
               "no alerts on a week with no attack"),
        _check("Fields still arriving",
               [f"no event carries '{f}': the detection is blind, tell the parser team" for f in absent],
               "every field the rule reads is present in today's events"),
    ]
    return {
        "id": str(rule.get("id", "")), "title": str(rule.get("title", "untitled")), "type": engine.kind(rule),
        "techniques": techniques(rule), "checks": checks, "tests": tests,
        "ships": all(c["passed"] for c in checks), "lucene": engine.lucene(rule),
        "alerts": alerts, "attack_alerts": sum(a["truth"] == "attack" for a in alerts),
        "false_positives": sum(a["truth"] == "benign" for a in alerts),
        "response": [str(s) for s in rule.get("response") or []],
        "tuning": str(rule.get("tuning", "")),
    }


def main(folder: str) -> int:
    failed = 0
    for path in sorted(Path(folder).glob("*.yml")):
        report = evaluate(path.read_text())
        failed += not report["ships"]
        print(("PASS " if report["ships"] else "FAIL ") + path.name)
        for check in report["checks"]:
            if not check["passed"]:
                print(f"     {check['name']}: {check['detail']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

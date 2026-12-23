"""Deterministic checks a Quality engineer applies before closing an issue or releasing a package."""

from datetime import date

BLOCKING = ("S1", "S2")


def definition_gaps(issue):
    gaps = [f"No {label}" for key, label in (("symptom", "symptom"), ("reproduce", "way to reproduce it"),
                                              ("owner", "owner")) if not issue[key]]
    if issue["severity"] in BLOCKING and not issue["containment"]:
        gaps.append("No containment for a high severity issue")
    return gaps


def run_passes(issue, run):
    return all(c["id"] in run["values"] and run["values"][c["id"]] <= c["max"] for c in issue["criteria"])


def closure_gaps(issue, build):
    gaps = definition_gaps(issue)
    if not issue["root_cause"]:
        gaps.append("No root cause")
    if not issue["corrective_action"]:
        gaps.append("No corrective action")
    if not issue["criteria"]:
        gaps.append("No test request with acceptance criteria")
    else:
        current = [r for r in issue["runs"] if r["build"] == build]
        stale = [r["id"] for r in issue["runs"] if r["build"] != build and run_passes(issue, r)]
        if not current:
            note = f" ({', '.join(stale)} passed on an older build, so it does not count)" if stale else ""
            gaps.append(f"No validation run on build {build}{note}")
        elif not run_passes(issue, current[-1]):
            gaps.append(f"Latest run on build {build} ({current[-1]['id']}) misses the acceptance criteria")
    for check in issue["regression"]:
        if check["result"] != "pass":
            gaps.append(f"Regression check not passed: {check['name']}")
    return gaps


def can_accept(issue):
    return issue["severity"] not in BLOCKING and issue["status"] != "Closed"


def readiness(issues, build):
    holds, limitations, minor = [], [], []
    for issue in issues:
        if issue["status"] == "Closed":
            continue
        line = {"id": issue["id"], "title": issue["title"], "severity": issue["severity"]}
        if issue["limitation"]:
            limitations.append({**line, "reason": issue["limitation"]})
        elif issue["severity"] == "S4":
            minor.append({**line, "reason": "Low severity, stays open"})
        else:
            gaps = closure_gaps(issue, build)
            holds.append({**line, "reason": gaps[0] if gaps else "Evidence complete, closure not yet recorded"})
    verdict = "Hold" if holds else "Release with known limitations" if limitations else "Ready to release"
    return {"verdict": verdict, "holds": holds, "limitations": limitations, "minor": minor}


def metrics(issues, today):
    open_issues = [i for i in issues if i["status"] != "Closed"]
    ages = [(date.fromisoformat(today) - date.fromisoformat(i["opened"])).days for i in open_issues]
    return {
        "open": len(open_issues),
        "oldest_days": max(ages, default=0),
        "recurring": sum(1 for i in open_issues if i["seen_before"]),
        "supplier_open": sum(1 for i in open_issues if i["source"] == "Supplier software"),
    }

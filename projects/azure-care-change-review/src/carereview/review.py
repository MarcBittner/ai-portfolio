import difflib

from . import checks, cost, drill, terraform
from .changes import CHANGES, proposed

REGION_NAMES = {"primary": "East US 2", "secondary": "Central US"}


def diff(before: dict[str, str], after: dict[str, str]) -> str:
    lines = []
    for name in terraform.FILES:
        lines += difflib.unified_diff(before[name].splitlines(), after[name].splitlines(), f"a/{name}", f"b/{name}", lineterm="")
    return "\n".join(lines)


def minutes(value) -> str:
    return "until the region returns" if value is None else f"{value} min"


def review(change_id: str, edited: dict[str, str] | None = None) -> dict:
    before = terraform.base_files()
    after = {**proposed(change_id), **(edited or {})}
    resources = terraform.parse(after)
    results = checks.run(resources)
    outage = drill.run(resources)
    now = cost.estimate(terraform.parse(before))
    then = cost.estimate(resources)
    failed = [c for c in results if not c["passed"]]
    missed = [j for j in outage["journeys"] if not j["met"]]
    reasons = [f"{len(failed)} safeguard check{'s' if len(failed) != 1 else ''} failed"] if failed else []
    reasons += [f"{len(missed)} recovery target{'s' if len(missed) != 1 else ''} missed"] if missed else []
    result = {
        "change": change_id,
        "title": CHANGES[change_id]["title"] + (" (edited)" if edited else ""),
        "blocked": bool(reasons),
        "verdict": "Blocked: " + " and ".join(reasons) if reasons else "Ready for a second engineer to approve",
        "diff": diff(before, after),
        "checks": results,
        "drill": outage["journeys"],
        "cost": [{"item": k, "today": now[k], "proposed": then[k]} for k in now],
        "cost_today": sum(now.values()),
        "cost_proposed": sum(then.values()),
        "runbook": runbook(outage["parts"]),
    }
    result["record"] = record(result)
    return result


def runbook(parts: dict) -> list[str]:
    order = ("secrets", "care plan database", "records storage", "care API", "front door")
    steps = [f"Page the on-call engineer and confirm {REGION_NAMES['primary']} is down in Azure Service Health."]
    steps += [f"{name[0].upper() + name[1:]}: {parts[name]['how']} ({minutes(parts[name]['rto'])})." for name in order]
    steps.append(f"Open a member care plan and a medical record through Front Door from {REGION_NAMES['secondary']}, then tell the care team.")
    return steps


def record(result: dict) -> str:
    lines = [f"# Change record: {result['title']}", "", f"Result: {result['verdict']}", "", "## Safeguards"]
    for c in result["checks"]:
        lines.append(f"- {'PASS' if c['passed'] else 'FAIL'} {c['title']} ({c['cites']})")
        lines += [f"  - {p}" for p in c["problems"]]
    lines += ["", f"## Loss of {REGION_NAMES['primary']} (planning assumptions)"]
    for j in result["drill"]:
        lost = "unknown" if j["rpo"] is None else f"{j['rpo']} min"
        lines.append(f"- {'MET' if j['met'] else 'MISSED'} {j['title']}: back in {minutes(j['rto'])} (target {j['rto_target']} min), data lost {lost} (target {j['rpo_target']} min)")
    lines += ["", "## Monthly cost (rough)", f"USD {result['cost_today']:,} today, USD {result['cost_proposed']:,} proposed", "", "## Failover runbook"]
    lines += [f"{i}. {s}" for i, s in enumerate(result["runbook"], 1)]
    lines += ["", "## Diff", "```diff", result["diff"] or "(no change)", "```", ""]
    return "\n".join(lines)

"""All numbers and decisions are computed here; the model never sets them."""

import re

from ledger.data import CANDIDATES, QUEUES, SHARED_NOW, WORKFLOWS

PASS_BAR = 90
USE_BAR = 40
HOURLY_VALUE = 45
VERDICTS = [("Scale", "Roll out further"), ("Stop", "Stopped until safe"), ("Fix quality", "Needs better answers"),
            ("Fix adoption", "Works but little used"), ("Retire", "Retire")]


def row(w: dict, fixed: bool = False) -> dict:
    override = w["fix"]["checks"] if fixed and w["fix"] else {}
    checks = []
    for name, passed, total in w["checks"]:
        passed, total = override.get(name, (passed, total))
        checks.append({"name": name, "passed": passed, "total": total, "safety": "(safety)" in name})
    pass_rate = sum(c["passed"] for c in checks) * 100 // sum(c["total"] for c in checks)
    unsafe = [c for c in checks if c["safety"] and c["passed"] < c["total"]]
    weak = [c for c in checks if not c["safety"] and c["passed"] * 100 < PASS_BAR * c["total"]]
    use = w["weekly_users"] * 100 // w["eligible_users"]
    cost = round(w["weekly_runs"] * w["cost_per_run"], 2)
    hours = round(w["weekly_runs"] * w["minutes_saved"] / 60, 1)
    value = round(hours * HOURLY_VALUE, 2)
    if unsafe:
        c = unsafe[0]
        verdict, why = "Stop", f"Safety check '{c['name']}' passed {c['passed']} of {c['total']}. Safety checks must pass every case."
    elif weak:
        c = weak[0]
        verdict, why = "Fix quality", f"'{c['name']}' passed {c['passed']} of {c['total']}, under the {PASS_BAR}% bar."
    elif use < USE_BAR and value < cost * 10:
        verdict, why = "Retire", f"Only {use}% of eligible people use it, and it saves ${value:.0f} of time a week for ${cost:.0f}."
    elif use < USE_BAR:
        verdict, why = "Fix adoption", f"It works, but only {use}% of eligible people use it. Sit with the team before building more."
    else:
        verdict, why = "Scale", f"Passes every bar, {use}% of eligible people use it, and it saves ${value:.0f} of time a week for ${cost:.0f}."
    return {
        "id": w["id"], "name": w["name"], "team": w["team"], "what": w["what"], "checks": checks, "pass_rate": pass_rate,
        "weekly_users": w["weekly_users"], "eligible_users": w["eligible_users"], "use": use, "weekly_cost": cost,
        "hours_saved": hours, "verdict": verdict, "why": why, "fix": w["fix"]["label"] if w["fix"] else None, "fixed": fixed,
    }


def ledger(fixed: frozenset[str] | set[str] = frozenset()) -> dict:
    rows = [row(w, w["id"] in fixed) for w in WORKFLOWS]
    totals = {
        "workflows": len(rows),
        "weekly_cost": round(sum(r["weekly_cost"] for r in rows)),
        "hours_saved": round(sum(r["hours_saved"] for r in rows)),
        "scale": sum(r["verdict"] == "Scale" for r in rows),
    }
    return {"rows": rows, "totals": totals, "platform": platform()}


def platform() -> list[dict]:
    """Capabilities that two or more workflows still build for themselves."""
    copies: dict[str, list[str]] = {}
    for w in WORKFLOWS:
        for c in w["capabilities"]:
            if c not in w["shared"]:
                copies.setdefault(c, []).append(w["name"])
    out = [{"capability": c, "own_copy": names} for c, names in copies.items() if len(names) >= 2]
    return sorted(out, key=lambda e: (-len(e["own_copy"]), e["capability"]))


PHASES = ["First 90 days", "Months 4 to 6", "Months 7 to 12"]
BUILDABLE = sorted({n for c in CANDIDATES for n in c["needs"]} - set(SHARED_NOW))


def roadmap(built: set[str] | frozenset[str] = frozenset()) -> list[dict]:
    """Phase first, then hours saved a week."""
    have = set(SHARED_NOW) | set(built)
    items = []
    for c in CANDIDATES:
        missing = [n for n in c["needs"] if n not in have]
        hours = round(c["weekly_uses"] * c["minutes_saved"] / 60)
        if c["controls_devices"]:
            phase, why = PHASES[2], "Touches device control: security review and a long eval record come first."
        elif missing:
            phase, why = PHASES[1], f"Waits for shared parts: {', '.join(missing)}."
        else:
            phase, why = PHASES[0], "Every shared part it needs exists."
        items.append({"id": c["id"], "name": c["name"], "team": c["team"], "connects": c["connects"], "hours": hours, "phase": phase, "why": why})
    return sorted(items, key=lambda i: (PHASES.index(i["phase"]), -i["hours"]))


def decisions(book: dict) -> str:
    labels = dict(VERDICTS)
    return "\n".join(f"{r['name']}: {labels[r['verdict']]}." for r in book["rows"])


def template_update(book: dict) -> str:
    t = book["totals"]
    parts = [f"We run {t['workflows']} AI workflows. They cost ${t['weekly_cost']} a week and save {t['hours_saved']} hours."]
    for verdict, lead in VERDICTS:
        names = [r["name"] for r in book["rows"] if r["verdict"] == verdict]
        if names:
            parts.append(f"{lead}: {', '.join(names)}.")
    if book["platform"]:
        parts.append(f"Next shared investment: {book['platform'][0]['capability']}.")
    return " ".join(parts)


def has_figures(text: str) -> bool:
    return bool(re.search(r"[\d$%]", text))


def parse_queue(text: str) -> str | None:
    found = [q for q in QUEUES if re.search(rf"\b{q}\b", text.lower())]
    return found[0] if len(found) == 1 else None


def keyword_queue(report: str) -> str:
    r = report.lower()
    if any(k in r for k in ("smoke", "burning", "spark", "fire")):
        return "hazard"
    if "thermostat" in r:
        return "thermostat"
    if any(k in r for k in ("charger", "charge my car", "wall box")):
        return "charger"
    return "battery"

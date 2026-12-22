"""Gap, readiness and date rules. Code decides; nothing here is a guess by a model."""

import math
from datetime import date, timedelta

from .library import CONTROLS

AT_RISK_DAYS = 14


def gap(control_id: str, row: dict) -> str | None:
    """Missing evidence is a gap, never a skip."""
    if row["passed"] is None:
        return "missing"
    if not row["passed"]:
        return "failed"
    if row["age_days"] > CONTROLS[control_id]["fresh_days"]:
        return "out of date"
    return None


def gaps(client: dict) -> list[str]:
    found = [k for k, row in client["evidence"].items() if gap(k, row)]
    return sorted(found, key=lambda k: -CONTROLS[k]["fix_days"])


def readiness(client: dict) -> dict:
    out = {}
    for framework in client["frameworks"]:
        keys = [k for k in client["evidence"] if framework in CONTROLS[k]["clauses"]]
        ok = sum(1 for k in keys if not gap(k, client["evidence"][k]))
        out[framework] = {"ok": ok, "total": len(keys), "percent": math.floor(100 * ok / len(keys))}
    return out


def forecast(clients: list[dict], analysts: dict, today: date) -> dict:
    """Each analyst clears their own queue in audit-date order, so one late client pushes the next."""
    result, queued = {}, {a: 0 for a in analysts}
    for c in sorted(clients, key=lambda c: c["days_to_audit"]):
        own = sum(CONTROLS[k]["fix_days"] for k in gaps(c))
        queued[c["analyst"]] += own
        need = math.ceil(queued[c["analyst"]] * 7 / analysts[c["analyst"]]["days_per_week"]) if own else 0
        slack = c["days_to_audit"] - need
        status = "will miss" if slack < 0 else "at risk" if own and slack < AT_RISK_DAYS else "on track"
        result[c["id"]] = {"fix_days": own, "ready_on": today + timedelta(days=need),
                           "audit_on": today + timedelta(days=c["days_to_audit"]), "slack_days": slack,
                           "status": status}
    return result


def long_date(d: date) -> str:
    return f"{d.day} {d:%B}"


def client_update(client: dict, outlook: dict, analyst: str) -> str:
    audit_on = long_date(outlook["audit_on"])
    open_gaps = gaps(client)
    lines = [f"Subject: {client['name']} compliance status, {client['audit']}", ""]
    if not open_gaps:
        lines.append(f"Good news: every control we test has current evidence. We are ready for {audit_on}.")
    elif outlook["status"] == "will miss":
        lines.append(f"At the current pace we will not be ready for {audit_on}. Our estimate is "
                     f"{long_date(outlook['ready_on'])}, {-outlook['slack_days']} days late.")
    else:
        lines.append(f"Your audit is on {audit_on}. We expect to be ready by {long_date(outlook['ready_on'])}, "
                     f"with {outlook['slack_days']} days to spare.")
    if open_gaps:
        lines += ["", f"What this means for the business ({len(open_gaps)} open items):"]
        lines += [f"- {CONTROLS[k]['name']}: {CONTROLS[k]['risk']}." for k in open_gaps[:3]]
        lines += ["", f"What we need from you: an owner on your side for \"{CONTROLS[open_gaps[0]]['name']}\" this week."]
    lines += ["", f"{analyst} is your day-to-day analyst."]
    return "\n".join(lines)

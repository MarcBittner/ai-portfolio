"""Per-project adoption, cost and delivery figures, and the program manager's draft status report."""

import math


def rate(active, total):
    return round(100 * active / total) if total else 0


def forecast(project):
    low, high = min(project["weekly_done"]), max(project["weekly_done"])
    mean = math.fsum(project["weekly_done"]) / len(project["weekly_done"])
    left = project["items_left"]
    return {
        "likely": math.ceil(left / mean),
        "best": math.ceil(left / high),
        "worst": math.ceil(left / low),
        "due": project["weeks_to_date"],
    }


def risks(project):
    found = []
    f = forecast(project)
    if f["likely"] > f["due"]:
        found.append(("Date", f"Likely {f['likely']} weeks of work, {f['due']} weeks to the date."))
    elif f["worst"] > f["due"]:
        found.append(("Date", f"On time at the usual pace, {f['worst']} weeks in a slow run against {f['due']}."))
    if project["token_cost"] > project["token_budget"]:
        found.append(("Cost", f"AI token cost ${project['token_cost']:,} is over the ${project['token_budget']:,} budget."))
    used = rate(project["devs_active"], project["devs"])
    if used < 60:
        found.append(("Adoption", f"Only {used}% of developers used an assistant in the last 30 days."))
    if project["defects_now"] > project["defects_before"]:
        found.append(("Quality", f"Escaped defects rose from {project['defects_before']} to {project['defects_now']}."))
    return [{"kind": k, "detail": d} for k, d in found]


def view(project):
    f = forecast(project)
    total = project["token_cost"] + project["people_cost"]
    return {
        **project,
        "forecast": f,
        "risks": risks(project),
        "dev_rate": rate(project["devs_active"], project["devs"]),
        "tpm_rate": rate(project["tpms_active"], project["tpms"]),
        "token_share": round(100 * project["token_cost"] / total, 1),
    }


def status_draft(project):
    p = view(project)
    f = p["forecast"]
    state = "At risk" if f["likely"] > f["due"] else "Watch" if f["worst"] > f["due"] else "On track"
    forecast_line = (
        f"Forecast: {p['items_left']} items left. Likely {f['likely']} weeks, range {f['best']} to {f['worst']}; "
        f"{f['due']} weeks to the date. [board {p['code']}, last {len(p['weekly_done'])} weeks]"
    )
    delivery_line = (
        f"Delivery: cycle time {p['cycle_before']} -> {p['cycle_now']} days, escaped defects "
        f"{p['defects_before']} -> {p['defects_now']}. [board {p['code']}]"
    )
    cost_line = f"Cost this month: people ${p['people_cost']:,}, AI tokens ${p['token_cost']:,}. [project code {p['code']}]"
    title = f"{p['name']}: {state} (draft for the program manager to correct and approve)"
    lines = [title, "", forecast_line, delivery_line, cost_line, "", "Risks:"]
    lines += [f"- {r['kind']}: {r['detail']}" for r in p["risks"]] or ["- None found by the rules."]
    return "\n".join(lines) + "\n"

"""Scoring, capacity fit, approval and the executive brief. All data and rules are made up."""

from datetime import date, timedelta

UNITS = {"curriculum": "Curriculum", "marketing": "Marketing", "product": "Product", "sales": "Sales"}
CRITERIA = {"viability": "Viability", "measurability": "Measurability", "impact": "Community impact"}
# Person-weeks next quarter: (capacity, already promised in the unit's plan)
PLANS = {"curriculum": (60, 46), "marketing": (40, 31), "product": (35, 27), "sales": (20, 12)}
BAR = 55


def score(idea: dict, weights: dict) -> int:
    total = sum(weights[k] for k in CRITERIA)
    if total == 0:
        raise ValueError("weights: at least one must be above zero.")
    return round(100 * sum(weights[k] * (idea[k] - 1) / 4 for k in CRITERIA) / total)


def board(ideas: list[dict], weights: dict, projects: list[dict]) -> dict:
    """Running projects take capacity first, then ideas in score order."""
    free = {u: cap - used for u, (cap, used) in PLANS.items()}
    running = {p["title"] for p in projects}
    for p in projects:
        for u in UNITS:
            free[u] -= p["effort"][u]
    rows = []
    for idea in sorted(ideas, key=lambda i: (-score(i, weights), i["title"])):
        if idea["title"] in running:
            continue
        points = score(idea, weights)
        short = {u: idea["effort"][u] - max(free[u], 0) for u in UNITS if idea["effort"][u] > max(free[u], 0)}
        if idea["viability"] == 1:
            verdict, why = "Decline", "Viability is 1 of 5: we cannot deliver it now."
        elif idea["measurability"] <= 2 or not idea["measure"].strip():
            verdict, why = "Shape first", "No clear way to tell whether it worked. Agree a measure first."
        elif points < BAR:
            verdict, why = "Park", f"Scores {points}, under the bar of {BAR}."
        elif short:
            verdict = "Wait for capacity"
            why = "Short of " + ", ".join(f"{n} person-week{'s' if n > 1 else ''} in {UNITS[u]}" for u, n in short.items()) + "."
        else:
            verdict, why = "Do now", "Clears the bar and fits what is left after existing commitments."
            for u in UNITS:
                free[u] -= idea["effort"][u]
        rows.append({**idea, "score": points, "verdict": verdict, "why": why})
    units = [{"id": u, "name": UNITS[u], "capacity": cap, "promised": used,
              "new": cap - used - free[u], "free": free[u]} for u, (cap, used) in PLANS.items()]
    return {"rows": rows, "units": units, "bar": BAR}


def approve(ideas: list[dict], weights: dict, projects: list[dict], title: str, owner: str,
            launch: date, today: date, override: str) -> dict:
    row = next((r for r in board(ideas, weights, projects)["rows"] if r["title"] == title), None)
    if row is None:
        raise ValueError("title: not an idea that is waiting.")
    if len(owner.strip()) < 2:
        raise ValueError("owner: name one person or role who owns it.")
    if not row["measure"].strip():
        raise ValueError("measure: write how we will know it worked.")
    days = (launch - today).days
    if days < 28:
        raise ValueError("launch: pick a date at least four weeks from today.")
    if row["verdict"] != "Do now" and len(override.strip()) < 10:
        raise ValueError(f"override: the framework says '{row['verdict']}'. {row['why']} "
                         "Write why leadership goes ahead anyway.")
    steps = [(0.15, "Scope and owner for each unit agreed"), (0.4, "Outline reviewed by thought leaders"),
             (0.75, "Draft ready and marketing plan agreed"), (1.0, "Launch"),
             ]
    milestones = [{"name": n, "due": (today + timedelta(days=round(days * f))).isoformat()} for f, n in steps]
    milestones.append({"name": "Report against the measure",
                       "due": (launch + timedelta(days=45)).isoformat()})
    return {"title": title, "owner": owner.strip(), "measure": row["measure"], "effort": row["effort"],
            "launch": launch.isoformat(), "override": override.strip() if row["verdict"] != "Do now" else "",
            "milestones": milestones}


def followups(tasks: list[dict], today: date) -> list[dict]:
    """One message per owner who has something late."""
    late: dict[str, list[dict]] = {}
    for t in tasks:
        if not t["done"] and t["due"] < today:
            late.setdefault(t["owner"], []).append(t)
    out = []
    for owner, items in late.items():
        lines = "\n".join(f"- {t['task']} (due {t['due'].isoformat()}, {(today - t['due']).days} days ago)" for t in items)
        out.append({"owner": owner, "count": len(items),
                    "message": f"Hello {owner}, from the last group meeting this is still open:\n{lines}\n"
                               "Can you give a new date, or say what is in the way?"})
    return out


def brief(ideas: list[dict], weights: dict, projects: list[dict], tasks: list[dict], today: date) -> str:
    b = board(ideas, weights, projects)
    total = sum(weights[k] for k in CRITERIA)
    lines = ["# AI and emerging technology: portfolio brief", "",
             f"{today.isoformat()}. Made-up demo data.", "",
             "Weights: " + ", ".join(f"{CRITERIA[k].lower()} {round(100 * weights[k] / total)}%" for k in CRITERIA) + "."]
    lines += ["", "## Running"]
    lines += [f"- {p['title']}: owner {p['owner']}, launch {p['launch']}. Measure: {p['measure']}"
              + (f" Approved against the framework: {p['override']}" if p["override"] else "") for p in projects] or ["- Nothing yet."]
    for head, verdict in (("Recommended to approve", "Do now"), ("Waiting for capacity", "Wait for capacity"),
                          ("Needs shaping", "Shape first"), ("Parked or declined", "Park")):
        hits = [r for r in b["rows"] if r["verdict"] == verdict or (verdict == "Park" and r["verdict"] == "Decline")]
        lines += ["", f"## {head}"] + ([f"- {r['title']} ({r['score']}): {r['why']}" for r in hits] or ["- None."])
    lines += ["", "## Capacity left next quarter, person-weeks, after the recommendations"]
    lines += [f"- {u['name']}: {u['free']} of {u['capacity']}" for u in b["units"]]
    late = followups(tasks, today)
    lines += ["", "## Late actions"] + ([f"- {f['owner']}: {f['count']}" for f in late] or ["- None."])
    return "\n".join(lines) + "\n"

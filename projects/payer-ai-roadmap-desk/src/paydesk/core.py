"""Planning rules for health plan AI ideas. All figures and ideas are made up."""

WEEKS_PER_MONTH = 52 / 12
AREAS = ["Utilization management", "Claims", "Care management", "Member services", "Administration"]
PATTERNS = {
    "rules": "Workflow automation with rules; no language model",
    "rag": "Retrieval over plan documents, answer with citations",
    "copilot": "Copilot drafts, a person edits and sends",
    "agent": "Agent gathers across systems, a person approves each action",
}

# id, area, name, items a month, minutes each, share a person can hand off %, data readiness 1-5,
# build points, run cost per item $, pattern, coverage decision, member facing
_ROWS = [
    ("pa-intake", AREAS[0], "Prior authorization intake: read the fax, fill the request", 6200, 14, 60, 4, 8, 0.12, "rules", False, False),
    ("pa-review", AREAS[0], "Clinical review packet: match the chart to the medical policy", 2800, 35, 40, 3, 13, 0.90, "agent", True, False),
    ("claim-pend", AREAS[1], "Pended claims: find why, propose the fix", 9000, 9, 45, 4, 8, 0.15, "agent", False, False),
    ("claim-appeal", AREAS[1], "Appeal letters: draft from the file and the plan document", 700, 55, 50, 3, 5, 0.70, "copilot", True, True),
    ("care-summary", AREAS[2], "Member summary before a care manager call", 3500, 18, 55, 2, 8, 0.60, "copilot", False, False),
    ("care-outreach", AREAS[2], "Care gap outreach list and message drafts", 4000, 6, 50, 2, 8, 0.20, "copilot", False, True),
    ("ms-benefits", AREAS[3], "Benefit questions: cited answer for the call agent", 14000, 7, 35, 4, 8, 0.08, "rag", False, False),
    ("ms-chat", AREAS[3], "Member chat that answers benefit questions", 8000, 8, 45, 3, 13, 0.25, "rag", False, True),
    ("adm-provider", AREAS[4], "Provider directory updates from emails and forms", 2500, 11, 70, 3, 5, 0.10, "rules", False, False),
    ("adm-rfp", AREAS[4], "First draft of proposal answers from past responses", 120, 90, 45, 4, 3, 0.80, "rag", False, False),
]
KEYS = ["id", "area", "name", "volume", "minutes", "share", "data", "points", "run_cost", "pattern", "coverage", "member"]
IDEAS = [dict(zip(KEYS, r, strict=True)) for r in _ROWS]
DEFAULTS = {"hourly_cost": 48.0, "point_cost": 9000.0, "points_per_wave": 21, "waves": 3}


def controls(idea):
    out = [("Baseline first", "Measure today's time and error rate before the pilot starts.")]
    if idea["coverage"]:
        out.append(("Clinician decides", "The tool never denies or reduces care. A licensed person makes and signs every adverse decision."))
        out.append(("Reason on record", "Each recommendation keeps the policy passage and chart line it rests on."))
    if idea["member"]:
        out.append(("Say it is AI", "The member is told, and can reach a person in one step."))
    if idea["pattern"] in ("rag", "copilot"):
        out.append(("Cite or drop", "A sentence with no source in the plan's documents is not shown."))
    if idea["pattern"] == "agent":
        out.append(("Approve each action", "The agent can read; anything that writes waits for a person."))
    out.append(("Protected health information", "Business associate agreement, only the fields needed, every access logged."))
    return [{"name": n, "rule": r} for n, r in out]


def score(idea, s):
    hours = idea["volume"] * idea["minutes"] * idea["share"] / 100 / 60
    yearly = 12 * (hours * s["hourly_cost"] - idea["volume"] * idea["run_cost"])
    build = idea["points"] * s["point_cost"]
    monthly = yearly / 12
    return {
        **idea,
        "hours": round(hours),
        "yearly": round(yearly),
        "build": round(build),
        "payback": round(build / monthly, 1) if monthly > 0 else None,
        "per_point": round(yearly / idea["points"]),
        "pattern_text": PATTERNS[idea["pattern"]],
        "controls": controls(idea),
    }


def plan(ideas, settings):
    """Fill waves by yearly value per build point, keeping capacity and the two entry rules."""
    s = {**DEFAULTS, **settings}
    rows = sorted((score(i, s) for i in ideas), key=lambda r: (-r["per_point"], r["id"]))
    free = [s["points_per_wave"]] * s["waves"]
    for r in rows:
        r["wave"], r["why"] = None, ""
        if r["yearly"] <= 0:
            r["why"] = "Costs more to run than the time it saves."
            continue
        first, notes = 1, []
        if r["data"] <= 2:
            first, notes = 2, ["data is not ready, so wave 1 is for getting it ready"]
        if r["coverage"]:
            first, notes = 2, [*notes, "it touches coverage decisions, so it waits for a proven pilot elsewhere"]
        for w in range(first - 1, s["waves"]):
            if free[w] >= r["points"]:
                free[w] -= r["points"]
                r["wave"] = w + 1
                break
        if r["wave"] is None:
            notes.append("no wave has room for its build")
        r["why"] = "; ".join(notes)
    chosen = [r for r in rows if r["wave"]]
    return {
        "settings": s,
        "ideas": rows,
        "used": [s["points_per_wave"] - f for f in free],
        "total": {"count": len(chosen), "hours": sum(r["hours"] for r in chosen),
                  "yearly": sum(r["yearly"] for r in chosen), "build": sum(r["build"] for r in chosen)},
    }


def readout(result):
    t = result["total"]
    lines = ["AI roadmap, draft for discussion (made-up figures)",
             f"{t['count']} ideas planned: about {t['hours']:,} staff hours a month, ${t['yearly']:,} a year after run cost, ${t['build']:,} to build."]
    for w in range(1, result["settings"]["waves"] + 1):
        lines.append(f"\nWave {w} (one quarter)")
        rows = [r for r in result["ideas"] if r["wave"] == w]
        lines += [f"- {r['name']}. {r['pattern_text']}. ${r['yearly']:,} a year, pays back in {r['payback']} months." for r in rows] or ["- Nothing planned."]
    waiting = [r for r in result["ideas"] if not r["wave"]]
    if waiting:
        lines.append("\nNot planned")
        lines += [f"- {r['name']}: {r['why']}" for r in waiting]
    lines.append("\nBefore any of it goes to production: a baseline, a pilot, and the go or stop rule agreed in writing.")
    return "\n".join(lines)


LIMITS = {"accuracy": 95.0, "override": 15.0, "saved": 25.0, "cases": 200}


def pilot(coverage, cases, correct, overridden, minutes_before, minutes_after, unsafe):
    """Go, hold or stop, from pilot counts. An unsafe output on a coverage workflow stops it."""
    accuracy = round(100 * correct / cases, 1)
    override = round(100 * overridden / cases, 1)
    saved = round(100 * (minutes_before - minutes_after) / minutes_before, 1)
    need_accuracy = 98.0 if coverage else LIMITS["accuracy"]
    checks = [
        ("Cases reviewed", f"{cases}", f"at least {LIMITS['cases']}", cases >= LIMITS["cases"]),
        ("Correct", f"{accuracy}%", f"at least {need_accuracy}%", accuracy >= need_accuracy),
        ("Changed by staff", f"{override}%", f"at most {LIMITS['override']}%", override <= LIMITS["override"]),
        ("Time saved", f"{saved}%", f"at least {LIMITS['saved']}%", saved >= LIMITS["saved"]),
        ("Unsafe outputs", f"{unsafe}", "none" if coverage else "at most 1", unsafe <= (0 if coverage else 1)),
    ]
    if not checks[-1][3]:
        verdict, why = "Stop", "Unsafe outputs: switch the pilot off and review each one."
    elif all(c[3] for c in checks):
        verdict, why = "Go", "Move to production with the same measures watched every week."
    else:
        verdict, why = "Hold", "Keep it a pilot until these pass: " + ", ".join(c[0].lower() for c in checks if not c[3]) + "."
    return {"verdict": verdict, "why": why, "checks": [dict(zip(["name", "got", "need", "ok"], c, strict=True)) for c in checks]}

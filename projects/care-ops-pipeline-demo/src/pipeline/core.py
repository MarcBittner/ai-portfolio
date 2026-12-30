from statistics import median

STAGES = ["Discover", "Diagnose", "Prioritize", "Design", "Pilot", "Validate", "Scale"]
# Share of each kind of work a tool can take over. Planning assumptions, shown to the visitor.
SHARES = {"retype": 0.8, "draft": 0.6, "search": 0.5, "wait": 0.3, "judgement": 0.0}
HOURLY_COST = 32
MIN_ADOPTION = 0.6
MIN_TIMINGS = 5

PRIVACY = {
    "public": ("Open", "Any approved assistant.", False),
    "business": ("Internal", "Company-licensed assistant only, never a personal account.", False),
    "staff": ("Restricted", "Company-licensed assistant with training on our data switched off.", True),
    "resident_health": ("Protected health information",
                        "Only a tool covered by a business associate agreement, minimum necessary fields, "
                        "a person checks every output.", True),
    "credentials": ("Blocked", "Passwords and keys never go into an AI tool. Redesign the step.", True),
}


def score(o):
    per_run = sum(s["minutes"] for s in o["steps"])
    saved = sum(s["minutes"] * SHARES[s["kind"]] for s in o["steps"])
    hours = saved * o["runs_per_week"] / 60
    weekly = hours * HOURLY_COST
    build = o["build_days"] * 8 * HOURLY_COST
    return {
        "minutes_per_run": round(per_run, 1),
        "minutes_saved_per_run": round(saved, 1),
        "hours_saved_per_week": round(hours, 1),
        "value_per_year": round(weekly * 52),
        "payback_weeks": round(build / weekly, 1) if weekly else None,
    }


def privacy(o):
    label, rule, review = PRIVACY[o["data"]]
    return {"label": label, "rule": rule, "needs_review": review, "blocked": o["data"] == "credentials"}


def pilot(o):
    p = o["pilot"]
    before, after = p["before"], p["after"]
    if len(before) < MIN_TIMINGS or len(after) < MIN_TIMINGS:
        return {"verdict": "not measured",
                "reasons": [f"Needs {MIN_TIMINGS} timings before and {MIN_TIMINGS} after "
                            f"({len(before)} and {len(after)} recorded)."]}
    b, a = median(before), median(after)
    gain = (b - a) / b
    target = o["target_percent"] / 100
    adoption = p["weekly_users"] / p["invited"] if p["invited"] else 0
    more_errors = p["errors_after"] > p["errors_before"]
    reasons = [
        f"Median time {b:g} → {a:g} minutes, {gain:.0%} faster against a target of {target:.0%}.",
        f"{p['weekly_users']} of {p['invited']} invited staff use it weekly ({adoption:.0%}; "
        f"the bar is {MIN_ADOPTION:.0%}).",
        f"Errors found in the sample: {p['errors_before']} before, {p['errors_after']} after.",
    ]
    if more_errors or gain < target / 2:
        verdict = "stop"
    elif gain < target or adoption < MIN_ADOPTION:
        verdict = "extend"
    else:
        verdict = "scale"
    return {"verdict": verdict, "reasons": reasons, "percent_faster": round(gain * 100),
            "adoption_percent": round(adoption * 100)}


def missing(o):
    """What still has to exist before this item may leave its stage."""
    stage, need = o["stage"], []
    if stage == "Discover":
        if len(o["steps"]) < 2:
            need.append("Map at least two steps as you watched them.")
        if not o["observed_with"].strip():
            need.append("Name the role you sat with while the work was done.")
    elif stage == "Diagnose":
        if not o["root_cause"].strip():
            need.append("Write the root cause, not the symptom.")
    elif stage == "Prioritize":
        if not o["owner"].strip():
            need.append("Name a business owner who will run it after the pilot.")
        if not score(o)["hours_saved_per_week"]:
            need.append("Nothing here can be saved: every step is judgement.")
    elif stage == "Design":
        if privacy(o)["blocked"]:
            need.append("Remove credentials from the workflow before anything is piloted.")
        elif privacy(o)["needs_review"] and not o["privacy_signoff"]:
            need.append("Get the privacy and security sign-off for this data.")
        if not o["training_plan"].strip():
            need.append("Say how staff will learn it.")
    elif stage == "Pilot":
        if pilot(o)["verdict"] == "not measured":
            need += pilot(o)["reasons"]
    elif stage == "Validate":
        v = pilot(o)["verdict"]
        if v != "scale":
            need.append(f"The pilot verdict is '{v}'. Only 'scale' goes on.")
        if privacy(o)["blocked"] or (privacy(o)["needs_review"] and not o["privacy_signoff"]):
            need.append("The privacy sign-off no longer stands.")
    else:
        need.append("Already at the last stage.")
    return need


def review(o):
    return {"score": score(o), "privacy": privacy(o), "pilot": pilot(o), "missing": missing(o)}


def rank(items):
    rows = [{"id": o["id"], **review(o)} for o in items]
    return sorted(rows, key=lambda r: (r["privacy"]["blocked"],
                                       r["score"]["payback_weeks"] is None,
                                       r["score"]["payback_weeks"] or 0))


def playbook(o):
    r = review(o)
    s = r["score"]
    lines = [f"# {o['name']}", f"Department: {o['department']} · Stage: {o['stage']}",
             f"Observed with: {o['observed_with'] or 'nobody yet'} · Owner: {o['owner'] or 'none'}", "",
             "## Work as observed"]
    lines += [f"{i}. {x['name']} ({x['minutes']:g} min, {x['kind']})" for i, x in enumerate(o["steps"], 1)]
    lines += ["", "## Root cause", o["root_cause"] or "Not written.", "", "## Expected value",
              f"{s['hours_saved_per_week']} hours a week, ${s['value_per_year']:,} a year "
              f"at ${HOURLY_COST}/hour; an estimate until the pilot.", "", "## Data rule",
              f"{r['privacy']['label']}: {r['privacy']['rule']}", "", "## Adoption",
              o["training_plan"] or "Not written.", "", "## Pilot",
              f"Verdict: {r['pilot']['verdict']}"]
    lines += [f"- {x}" for x in r["pilot"]["reasons"]]
    return "\n".join(lines) + "\n"

"""The fixed rules: whether a pilot can start, how each engagement is doing, and the weekly note."""

from datetime import date

from . import data

SMALL_CELL = 11
THIN_COHORT = 500
RANK = {"On track": 0, "Watch": 1, "At risk": 2}


def _check(cid, title, status, why, fix=""):
    return {"id": cid, "title": title, "status": status, "why": why, "fix": fix}


def _checks(p):
    decision = p["decision"].strip()
    yield (
        _check("decision", "Decision it changes", "pass", decision)
        if len(decision) >= 15
        else _check("decision", "Decision it changes", "fix", "No decision is named.", "Write the one decision the client will make with it.")
    )
    yield (
        _check("sponsor", "Senior sponsor", "pass", "A sponsor owns the result.")
        if p["sponsor"]
        else _check("sponsor", "Senior sponsor", "stop", "Nobody on the client side owns the result.", "Name a sponsor before any work starts.")
    )
    base, target = p["baseline"], p["target"]
    if target is None or not p["metric"].strip() or (base is not None and base == target):
        yield _check("metric", "Success measure", "stop", "There is no number that says the pilot worked.",
                     "Agree a measure and a target that differs from today's value.")
    elif base is None:
        yield _check("metric", "Success measure", "fix", f"Target {target:g}, but today's value is unknown.", "Measure today's value in week 1.")
    else:
        yield _check("metric", "Success measure", "pass", f"{p['metric']}: {base:g} today, target {target:g}.")
    n = p["patients"]
    if n < SMALL_CELL:
        yield _check("cohort", "Enough patients", "stop", f"{n} patients cannot be reported at all.", "Widen the cohort.")
    elif n < THIN_COHORT:
        yield _check("cohort", "Enough patients", "fix", f"{n:,} patients is thin for a pattern to hold.",
                     f"Widen the cohort to {THIN_COHORT} or more, or call it exploratory.")
    else:
        yield _check("cohort", "Enough patients", "pass", f"{n:,} patients.")
    g = p["smallest_group"]
    if g < SMALL_CELL:
        yield _check("privacy", "Small groups", "fix", f"The smallest reporting group has {g}; groups under {SMALL_CELL} are hidden.",
                     "Merge groups or suppress them in every output.")
    else:
        yield _check("privacy", "Small groups", "pass", f"Smallest reporting group: {g:,}.")
    need, lag = p["freshness_weeks"], data.DATA_LAG_WEEKS
    if need < lag:
        yield _check("freshness", "Data arrives in time", "stop",
                     f"The client needs data at most {need} week{'' if need == 1 else 's'} old; it arrives {lag} weeks late.",
                     "Change the use so older data is enough, or find a faster source.")
    else:
        yield _check("freshness", "Data arrives in time", "pass", f"Data arrives {lag} weeks late; {need} weeks old is acceptable.")
    status, why, fix = {
        "approved": ("pass", "Data use is approved.", ""),
        "in_review": ("fix", "Data use approval is still in review.", "Get a date for it and keep build work off client data until then."),
        "not_asked": ("stop", "Nobody has asked whether this data may be used this way.", "Start the data use review."),
    }[p["approval"]]
    yield _check("approval", "Data use approval", status, why, fix)
    if p["human_review"]:
        yield _check("review", "A person checks the AI", "pass", "A person reviews the output before it is used.")
    else:
        status = "stop" if p["use"] == "patient" else "fix"
        yield _check("review", "A person checks the AI", status, "Nobody reviews the AI output before it is used.",
                     "Name who reviews it and how many items they sample.")
    w = p["weeks"]
    if 4 <= w <= 12:
        yield _check("length", "Pilot length", "pass", f"{w} weeks.")
    else:
        yield _check("length", "Pilot length", "fix", f"{w} weeks is {'too short to show a result' if w < 4 else 'a project, not a pilot'}.",
                     "Plan 4 to 12 weeks and cut scope to fit.")


def _plan(weeks):
    weeks = max(4, weeks)
    first, last = max(1, weeks // 5), max(1, weeks // 5)
    build = max(1, (weeks - first - last) // 2)
    spans = [("Agree the measure, take today's value, confirm data use", first), ("Build the smallest version that answers the question", build),
             ("Client users try it; fix what they find", weeks - first - last - build), ("Measure against the target; decide: stop, extend or buy", last)]
    out, start = [], 1
    for name, length in spans:
        out.append({"name": name, "from": start, "to": start + length - 1})
        start += length
    return out


def scope(p: dict) -> dict:
    checks = list(_checks(p))
    found = {c["status"] for c in checks}
    verdict = "Do not start yet" if "stop" in found else "Start after fixes" if "fix" in found else "Ready to start"
    plan = _plan(p["weeks"])
    lines = [f"PILOT SCOPE ({verdict})", f"Decision: {p['decision'].strip() or 'not named'}",
             f"Measure: {next(c for c in checks if c['id'] == 'metric')['why']}", f"Length: {p['weeks']} weeks", "", "Before we start:"]
    lines += [f"- {c['title']}: {c['fix']}" for c in checks if c["status"] != "pass"] or ["- Nothing open."]
    lines += ["", "Plan:"] + [f"- Weeks {s['from']}-{s['to']}: {s['name']}" for s in plan]
    return {"verdict": verdict, "checks": checks, "plan": plan, "sheet": "\n".join(lines)}


def _progress(m):
    return max(0.0, min(1.0, (m["current"] - m["baseline"]) / (m["target"] - m["baseline"])))


def _day(d: date):
    return f"{d:%b} {d.day}"


def health(e: dict, done=(), met=()) -> dict:
    today = data.TODAY
    milestones = [{**m, "done": m["done"] or m["id"] in done} for m in e["milestones"]]
    for m in milestones:
        m["overdue"] = not m["done"] and m["due"] < today
    status, reasons, actions = "On track", [], []

    def flag(level, reason, action):
        nonlocal status
        status = max(status, level, key=RANK.get)
        reasons.append(reason)
        actions.append((RANK[level], action))

    late = [m for m in milestones if m["overdue"]]
    if late:
        level = "At risk" if len(late) > 1 or (today - late[0]["due"]).days > 14 else "Watch"
        flag(level, f"{len(late)} overdue: {', '.join(m['name'] for m in late)}.", f"Agree a new date for '{late[0]['name']}' and say why it slipped.")
    last = today if e["id"] in met else e["last_sponsor_meeting"]
    quiet = (today - last).days
    if quiet > 14:
        flag("At risk" if quiet > 21 else "Watch", f"No sponsor meeting for {quiet} days.", "Book 30 minutes with the sponsor this week.")
    progress = _progress(e["metric"])
    elapsed = max(0.0, min(1.0, (today - e["start"]).days / (e["end"] - e["start"]).days))
    gap = elapsed - progress
    if gap > 0.15:
        flag("At risk" if gap > 0.3 else "Watch",
             f"The measure is {progress:.0%} of the way to target with {elapsed:.0%} of the time gone.",
             "Review why the measure is behind; narrow the scope or reset the target with the sponsor.")
    days = (e["renewal"] - today).days
    renewal_flag = days <= 90 and status != "On track"
    expansion = e["open_ask"] if progress >= 0.8 and status == "On track" else ""
    action = max(actions, key=lambda a: a[0])[1] if actions else ("Size the second use and put it to the sponsor." if expansion else
                                                                   "Keep the plan; report at the next sponsor meeting.")
    return {"status": status, "reasons": reasons, "next": action, "progress": round(progress, 2), "elapsed": round(elapsed, 2),
            "renewal_days": days, "renewal_flag": renewal_flag, "expansion": expansion, "quiet_days": quiet, "milestones": milestones}


def note(e: dict, done=(), met=()) -> str:
    h = health(e, done, met)
    m = e["metric"]
    closed = [x["name"] for x in h["milestones"] if x["done"]]
    late = [x["name"] for x in h["milestones"] if x["overdue"]]
    coming = sorted((x for x in h["milestones"] if not x["done"] and not x["overdue"]), key=lambda x: x["due"])
    lines = [f"Subject: {e['client']}, weekly pilot update, {_day(data.TODAY)}", "", f"Pilot: {e['pilot']}",
             f"Status: {h['status']}", f"Measure: {m['name']}: {m['current']}{m['unit']} (started at {m['baseline']}, target {m['target']})",
             f"Done: {'; '.join(closed) or 'nothing yet'}"]
    if late:
        lines.append(f"Late: {'; '.join(late)}")
    if coming:
        lines.append(f"Coming: {coming[0]['name']} by {_day(coming[0]['due'])}")
    lines.append(f"Next step: {h['next']}")
    return "\n".join(lines)

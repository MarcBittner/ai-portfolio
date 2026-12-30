from datetime import date

EXTRA = {
    "runbook": "Runbook written and tried by someone who did not build it",
    "client_owner": "A named person at the client owns the result",
    "support": "How to report a fault, and who answers, is agreed",
}


def _d(day: date) -> str:
    return f"{day:%b} {day.day}"


def _finding(level, what, ask, fix):
    return {"level": level, "what": what, "ask": ask, "fix": fix}


def check_one(m: dict, by_id: dict, sow: dict, today: date) -> list[dict]:
    out = []
    finished = m["done"] == 100
    slip = (m["forecast"] - m["due"]).days
    if not finished and m["due"] < today:
        out.append(_finding("red", f"Due {_d(m['due'])} and {m['done']}% done.",
                            "What is left, and on which day will it be finished?",
                            "Give the client a new date today, with what moves because of it."))
    elif not finished and slip > 0:
        out.append(_finding("red" if slip > 7 else "amber",
                            f"Forecast is {slip} days past the due date of {_d(m['due'])}.",
                            "What changed since the date was agreed?",
                            "Cut or split the scope to keep the date, or raise the new date now."))
    spent = round(100 * m["used"] / m["est"])
    if not finished and spent - m["done"] > 20:
        out.append(_finding("amber", f"{spent}% of the hours are used for {m['done']}% of the work.",
                            "How many hours are needed to finish, counted from today?",
                            "Re-estimate with the technical lead and check the budget in the SoW."))
    elif spent > 110:
        out.append(_finding("amber", f"{m['used']} hours used against {m['est']} estimated.",
                            "Where did the extra hours go?",
                            "Record the cause and correct the next estimate."))
    if m["tests"] == "fail":
        out.append(_finding("red", "Tests are failing.", "Which cases fail, and can the client hit them?",
                            "Hold the demo of this part until they pass."))
    if finished and (m["tests"] != "pass" or not m["signoff"]):
        missing = [t for t, gone in (("a passing test run", m["tests"] != "pass"),
                                     ("the client's sign-off", not m["signoff"])) if gone]
        out.append(_finding("amber", f"Called done without {' or '.join(missing)}.",
                            "Who checked this, on which data, and where is the record?",
                            "Run the tests and book a review with the client this week."))
    before = by_id.get(m["after"])
    if before and not finished:
        if before["done"] < 100 and before["forecast"] >= m["due"]:
            out.append(_finding("red", f"Waits for {before['id']}, forecast {_d(before['forecast'])}, on or after its own due date.",
                                f"What can start before {before['id']} is finished?",
                                "Re-plan the order of work or move this date."))
        elif before["done"] == 100 and (before["tests"] != "pass" or not before["signoff"]):
            out.append(_finding("amber", f"Builds on {before['id']}, which nobody has validated.",
                                f"What breaks here if {before['id']} turns out wrong?",
                                f"Validate {before['id']} before more is built on it."))
    if m["sow"] not in sow:
        out.append(_finding("amber", "Not in the statement of work.",
                            "Who asked for this, and who pays for it?",
                            "Write a change request before anyone works on it."))
    if not m["owner"]:
        out.append(_finding("amber", "No owner.", "Who answers for this milestone?", "Name one person."))
    return out


def review(today: date, sow: dict, milestones: list[dict], extra: list[str]) -> dict:
    by_id = {m["id"]: m for m in milestones}
    rows = []
    for m in milestones:
        found = check_one(m, by_id, sow, today)
        levels = {f["level"] for f in found}
        evidence = "red" if "red" in levels else "amber" if found else "green"
        rows.append({"id": m["id"], "name": m["name"], "says": m["says"], "evidence": evidence,
                     "disputed": m["says"] == "green" and evidence != "green", "findings": found})
    gaps = [f"{key} {title}" for key, title in sow.items() if key not in {m["sow"] for m in milestones}]
    due = [m for m in milestones if m["due"] <= today]
    hit = [m for m in due if m["done"] == 100 and m["tests"] == "pass" and m["signoff"]]
    slip = max(((m["forecast"] - m["due"]).days for m in milestones if m["done"] < 100), default=0)
    overall = "red" if any(r["evidence"] == "red" for r in rows) else \
        "amber" if gaps or any(r["evidence"] == "amber" for r in rows) else "green"

    exit_checks = [
        ("Every deliverable in the statement of work has a milestone", not gaps),
        ("Every milestone is finished", all(m["done"] == 100 for m in milestones)),
        ("Every milestone has a passing test run", all(m["tests"] == "pass" for m in milestones)),
        ("The client has signed off every milestone", all(m["signoff"] for m in milestones)),
        ("Every milestone has an owner", all(m["owner"] for m in milestones)),
        *((text, key in extra) for key, text in EXTRA.items()),
    ]
    summary = {"overall": overall, "disputed": sum(r["disputed"] for r in rows),
               "claimed_green": sum(r["says"] == "green" for r in rows),
               "hit": len(hit), "due": len(due), "slip": max(slip, 0)}
    return {"summary": summary, "rows": rows, "gaps": gaps,
            "exit": [{"text": t, "ok": ok} for t, ok in exit_checks],
            "ready": all(ok for _, ok in exit_checks),
            "note": note(today, summary, rows, gaps)}


def note(today: date, s: dict, rows: list[dict], gaps: list[str]) -> str:
    lines = [f"Subject: Weekly sync, {_d(today)}: {s['overall'].upper()}", "",
             f"Validated milestones due by today: {s['hit']} of {s['due']}. Largest forecast slip: {s['slip']} days.", ""]
    good = [f"- {r['id']} {r['name']}" for r in rows if r["evidence"] == "green"]
    lines += ["On track:", *(good or ["- nothing we can show evidence for"]), "", "Needs attention:"]
    for r in rows:
        if r["findings"]:
            lines.append(f"- {r['id']} {r['name']} ({r['evidence']}): " + " ".join(f["what"] for f in r["findings"]))
            lines.append(f"  Next: {r['findings'][0]['fix']}")
    lines += [f"- No milestone yet for {g}" for g in gaps]
    if not gaps and all(not r["findings"] for r in rows):
        lines.append("- nothing this week")
    return "\n".join(lines)

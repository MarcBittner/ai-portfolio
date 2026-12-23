"""Writes teaching material from one replayed run. Plain templates over the timeline; no language model."""

from .scenarios import ACTIONS, PAGE_MINUTE, SCENARIOS


def findings(run):
    sc = SCENARIOS[run["scenario"]]
    taken = run["taken"]
    changes = [a for a in taken if ACTIONS[a]["group"] == "Change"]
    wrong = [a for a in changes if a != sc["fix"]]
    looked = taken.index(sc["fix"]) if sc["fix"] in taken else len(taken)
    good, gaps = [], []
    if taken[:1] == ["declare"]:
        good.append("The incident was declared before anything else, so there was one place to follow it.")
    elif "declare" not in taken:
        gaps.append(("Nobody declared the incident.", "Declare on every page at SEV3 or above."))
    if "status" in taken:
        good.append("People outside the response got a status update.")
    else:
        gaps.append(("No status update was posted.", "Give the first status update an owner and a time limit."))
    if wrong:
        names = ", ".join(ACTIONS[a]["label"].lower() for a in wrong)
        gaps.append((f"Changes that did not fix it: {names}.", "Name the evidence for a change before making it."))
    if any(a in sc["clues"] for a in taken[:looked]):
        good.append("Evidence was read before the fix.")
    else:
        gaps.append(("The fix was made without reading any evidence.", "Put deploys, logs and database on the page."))
    return good, gaps


def _timeline(run):
    return [f"- {e['minute']:>3} min  {e['text']}" + (f" -- {e['note']}" if e.get("note") else "") for e in run["events"]]


def review(run):
    sc = SCENARIOS[run["scenario"]]
    good, gaps = findings(run)
    took = run["resolved_minute"]
    out = [f"# Post-incident review: {sc['title']}", "",
           f"Service: {sc['service']}. Severity: {sc['severity']}.",
           (f"Resolved {took} minutes after errors began. {run['failed_requests']:,} failed requests, "
            f"{run['budget_spent_pct']}% of the 30-day error budget (99.9% target)."),
           "", "## Cause", sc["cause"], "", "## Timeline", *_timeline(run),
           "", "## What helped", *([f"- {g}" for g in good] or ["- Nothing recorded."]),
           "", "## What to change", *([f"- {g} Action: {a}" for g, a in gaps] or ["- No gaps in this run."]),
           "", "This review describes the system and the process, not the responder."]
    return "\n".join(out)


def talk(run):
    sc = SCENARIOS[run["scenario"]]
    _, gaps = findings(run)
    lesson = gaps[0][1] if gaps else "Name the evidence for a change before making it."
    return "\n".join([
        f"# Talk outline: {run['resolved_minute']} minutes of \"{sc['title'].lower()}\"", "",
        f"One takeaway: {lesson}", "",
        f"1. The page (2 min). Put the {sc['severity']} page on screen and ask the room what they would do first.",
        "2. Live replay (8 min). Let the room pick each step. Show the error chart after every choice.",
        f"3. The cause (3 min). {sc['cause']}",
        (f"4. The cost (2 min). {run['failed_requests']:,} failed requests, "
         f"{run['budget_spent_pct']}% of the month's error budget."),
        "5. Automate it (5 min). Run the workflow with and without the evidence check.",
        "6. Your turn (5 min). Each person writes down one rule their own runbook is missing.",
    ])


def workshop(run):
    sc = SCENARIOS[run["scenario"]]
    out = [f"# Workshop guide: {sc['title']}", "", "Pause after each step and ask the question under it.", ""]
    step = 0
    for e in run["events"]:
        if e["kind"] not in ACTIONS:
            continue
        step += 1
        group = ACTIONS[e["kind"]]["group"]
        question = {"Look": "What did this rule out?",
                    "Tell people": "Who needs to hear this, and what do they do with it?",
                    "Change": "What evidence supported this change, and how would you undo it?"}[group]
        out += [f"## Step {step}, minute {e['minute']}: {e['text']}", *([e["note"]] if e.get("note") else []),
                f"Ask: {question}", ""]
    out += ["## Close", f"The page arrived at minute {PAGE_MINUTE}. What could have paged sooner?"]
    return "\n".join(out)


FORMATS = {"review": review, "talk": talk, "workshop": workshop}

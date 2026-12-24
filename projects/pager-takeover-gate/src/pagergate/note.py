"""The decision as a page for the people who are not in the room."""
from .plan import MIN_ROTATION
from .replay import FALSE_PER_WEEK, LIMIT


def handover_note(board: dict, roster: dict) -> str:
    plan = board["plan"]
    days = round(board["days"])
    summary = (f"Replay of {days} days, {board['from']} to {board['to']}. {board['totals']['incidents']} incidents, "
               f"{board['totals']['missed']} without a page in time.")
    out = ["# Pager handover note", "", summary, "", "## Decision", ""]
    if plan["take"]:
        out.append(f"SRE takes the pager for **{', '.join(plan['take'])}**. That is {plan['hours']:g} h of first-line "
                   f"work a week (limit {roster['hours']:g} h) and {plan['nights']} nights with a page in the period "
                   f"(limit {plan['allowed_nights']}).")
    else:
        out.append("SRE takes no pager yet.")
    out += ["", f"Rotation: {roster['sre']} SRE and {roster['borrowed']} borrowed from product teams.", ""]
    for s in board["services"]:
        if s["name"] in plan["take"]:
            verdict = "SRE takes the pager"
        elif s["ready"]:
            verdict = "ready, stays with the team for now"
        else:
            verdict = "not ready, stays with the team"
        out += [f"## {s['name']}: {verdict}", ""]
        if s["name"] in plan["left"]:
            out += [f"- {plan['left'][s['name']]}"]
        out += [f"- To do: {b['text']}" for b in s["blockers"]]
        out += [f"- {i['id']} ({i['when']}): " + (f"pages after {i['minutes']} min" if i["minutes"] is not None
                                                   else "pages nobody")
                + f", limit {s['limit']} min. In reality the {i['reported_by']} reported it after "
                  f"{i['phone_minutes']} min." for i in s["incidents"]]
        out += [f"- Not proven: {n}" for n in s["notes"]]
        out.append("")
    out.append(f"""## Rules used

- A page must come within {LIMIT[1]} min (tier 1), {LIMIT[2]} min (tier 2) or {LIMIT[3]} working minutes (tier 3) \
of the start of every incident in the period.
- At most {FALSE_PER_WEEK} page a week with nothing wrong, per service.
- No resident identifier in an alert, a runbook link in every page.
- Tier 1 and 2 need {MIN_ROTATION} people, so that nobody is on call more than one week in {MIN_ROTATION}.
""")
    return "\n".join(out)

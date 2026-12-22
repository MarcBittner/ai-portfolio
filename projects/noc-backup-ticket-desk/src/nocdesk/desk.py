"""One visitor's shift queue, held in memory."""

from . import data, rules

NEXT_UPDATE = {"P1": "09:00", "P2": "11:00", "P3": "16:00"}


class Refused(ValueError):
    pass


def new_state():
    return {
        job["id"]: {"state": "open", "checked": [], "notes": [], "escalated_to": [], "update_sent": False}
        for job in data.JOBS
    }


def _job(job_id):
    for job in data.JOBS:
        if job["id"] == job_id:
            return job
    raise KeyError(job_id)


def ticket(state, job_id):
    job = _job(job_id)
    mine = state[job_id]
    customer = data.CUSTOMERS[job["customer"]]
    why = rules.cause(job)
    level = rules.priority(job)
    return {
        **job,
        **mine,
        "number": f"T-{1040 + int(job_id[1:])}",
        "customer_name": customer,
        "priority": level,
        "reasons": rules.reasons(job),
        "checks": rules.CHECKS[why],
        "escalation": rules.escalation(job),
        "change_plan": rules.change_plan(job),
        "next_update": NEXT_UPDATE[level],
        "customer_update": rules.customer_update(job, customer, mine["state"], NEXT_UPDATE[level]),
    }


def board(state):
    tickets = [ticket(state, job["id"]) for job in data.JOBS if rules.cause(job)]
    tickets.sort(key=lambda t: (rules.PRIORITY_RANK[t["priority"]], -(t["last_good_hours"] - t["rpo_hours"])))
    open_ones = [t for t in tickets if t["state"] != "resolved"]
    return {
        "jobs_checked": len(data.JOBS),
        "healthy": len(data.JOBS) - len(tickets),
        "open": len(open_ones),
        "p1": sum(t["priority"] == "P1" for t in open_ones),
        "past_rpo": sum(rules.rpo_breached(t) for t in open_ones),
        "tickets": tickets,
    }


def _note(mine, text):
    mine["notes"].append(text)


def act(state, job_id, action, note="", next_step="", checks=None):
    job = _job(job_id)
    mine = state[job_id]
    if not rules.cause(job):
        raise Refused("This job is healthy and has no ticket")
    if mine["state"] == "resolved":
        raise Refused("This ticket is closed")
    steps = rules.CHECKS[rules.cause(job)]
    if checks is not None:
        mine["checked"] = sorted({i for i in checks if 0 <= i < len(steps)})
    note, next_step = note.strip(), next_step.strip()

    if action == "note":
        if not note or not next_step:
            raise Refused("A ticket note needs both what you did and the next step")
        _note(mine, f"Done: {note} Next: {next_step}")
    elif action == "send_update":
        mine["update_sent"] = True
        _note(mine, "Customer update recorded as sent (demo: nothing is emailed)")
    elif action == "escalate":
        if not note:
            raise Refused("Write what you did before escalating, so the next engineer does not repeat it")
        if not mine["checked"]:
            raise Refused("Tick at least one first check before escalating")
        to = sorted({e["to"] for e in rules.escalation(job) if e["to"] != "Customer contact"}) or ["Senior engineer"]
        mine["state"], mine["escalated_to"] = "escalated", to
        done = "; ".join(steps[i] for i in mine["checked"])
        _note(mine, f"Escalated to {', '.join(to)}. Checked: {done}. Found: {note}")
        mine["update_sent"] = False
    elif action == "resolve":
        missing = []
        if len(mine["checked"]) < len(steps):
            missing.append("every first check ticked")
        if not note:
            missing.append("a closing note")
        needs = {e["to"] for e in rules.escalation(job)}
        if "Senior engineer" in needs and mine["state"] != "escalated":
            missing.append("escalation to a senior engineer")
        if "Customer contact" in needs and not mine["update_sent"]:
            missing.append("a customer update recorded as sent")
        if missing:
            raise Refused("Cannot close yet. Still needed: " + ", ".join(missing))
        mine["state"] = "resolved"
        _note(mine, f"Resolved: {note}")
    else:
        raise Refused("Unknown action")
    return ticket(state, job_id)


def handover(state):
    lines = ["Shift handover: open backup tickets", ""]
    for t in board(state)["tickets"]:
        if t["state"] == "resolved":
            continue
        last = t["notes"][-1] if t["notes"] else "No notes yet."
        lines.append(f"{t['number']} {t['priority']} {t['customer_name']}: {t['system']} ({t['state']}). "
                     f"Next customer update {t['next_update']}. {last}")
    return "\n".join(lines)

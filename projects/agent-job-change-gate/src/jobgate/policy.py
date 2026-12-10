"""Fixed rules that decide what happens to a proposed change. No model is involved."""

from . import operations
from .scheduler import clock, find_cycle, finish_times

AGENTS = {
    "finance-ops-agent": {
        "team": "finance",
        "may": ["reschedule", "set_retries", "add_dependency", "remove_dependency"],
    },
    "platform-agent": {"team": "platform", "may": ["reschedule", "set_retries", "set_enabled"]},
}

MARGIN = 30


def _finding(rule, level, text):
    return {"rule": rule, "level": level, "text": text}


def check(agent: str, ops: list[dict], jobs: dict) -> dict:
    who = AGENTS[agent]
    out = []

    for o in ops:
        job = jobs[o["job"]]
        if o["op"] not in who["may"]:
            out.append(_finding("scope", "block", f"{agent} is not granted {o['op']}."))
        if job["team"] != who["team"]:
            text = f"{job['title']} belongs to the {job['team']} team, not {who['team']}."
            out.append(_finding("ownership", "block", text))
        if o["op"] == "set_retries" and o["value"] > job["retries"] and not job["idempotent"]:
            text = f"{job['title']} is not safe to run twice. A retry could pay a vendor twice."
            out.append(_finding("retry-safety", "block", text))
        if o["op"] == "remove_dependency":
            if job["money"]:
                text = f"{job['title']} moves money; its upstream checks cannot be removed."
                out.append(_finding("money-ordering", "block", text))
            else:
                text = "Removing a dependency lets a job run on data that may not be ready."
                out.append(_finding("ordering", "approval", text))

    after = operations.apply(ops, jobs)
    cycle = find_cycle(after)
    impact = []
    if cycle:
        titles = " -> ".join(after[n]["title"] for n in cycle)
        out.append(_finding("dependency-cycle", "block", f"This creates a loop: {titles}."))
    else:
        old, new = finish_times(jobs), finish_times(after)
        for name, job in after.items():
            a, b = old[name], new[name]
            if a == b:
                continue
            impact.append(
                {
                    "job": job["title"],
                    "before": clock(a) if a is not None else "not run",
                    "after": clock(b) if b is not None else "not run",
                    "deadline": clock(job["deadline"]) if job["deadline"] else None,
                }
            )
            if b is None:
                text = f"{job['title']} would no longer run."
                if any(o["job"] == name and o["op"] == "set_enabled" for o in ops):
                    out.append(_finding("job-off", "approval", text))
                else:
                    out.append(_finding("downstream-stops", "block", text))
            elif job["deadline"] and b > job["deadline"]:
                text = (
                    f"{job['title']} would finish {clock(b)}, "
                    f"{b - job['deadline']} minutes after its {clock(job['deadline'])} deadline."
                )
                out.append(_finding("deadline", "block", text))
            elif job["deadline"] and job["deadline"] - b < MARGIN:
                text = f"{job['title']} would have only {job['deadline'] - b} minutes of slack."
                out.append(_finding("slack", "approval", text))

    for name in sorted({o["job"] for o in ops}):
        if jobs[name]["money"]:
            text = f"{jobs[name]['title']} moves money. A person signs off every change to it."
            out.append(_finding("money", "approval", text))
    if len(ops) > 3:
        out.append(_finding("size", "approval", "More than three operations in one change."))

    levels = {f["level"] for f in out}
    verdict = "blocked" if "block" in levels else "needs_approval" if levels else "auto_apply"
    return {"verdict": verdict, "findings": out, "impact": impact}

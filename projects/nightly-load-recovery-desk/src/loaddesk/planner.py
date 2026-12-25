"""Decides what is wrong, what may be rerun, in what order, and what happens to each report."""
from datetime import date, datetime, timedelta
from itertools import combinations
from statistics import median

from .inputs import InputError, Run, Runbook, Task

SHORT, HIGH, ENOUGH_NIGHTS = 0.7, 1.5, 4
GUESS_MINUTES = 10
FAR = datetime.max


def _volume(counts: dict[date, int], day: date) -> tuple[str, str] | None:
    before = [n for d, n in counts.items() if d < day]
    if day not in counts or len(before) < ENOUGH_NIGHTS:
        return None
    usual, got = median(before), counts[day]
    if got < SHORT * usual:
        return "short", (f"{got:,} rows. The median of {len(before)} earlier nights is {usual:,.0f}. "
                        f"The limit is {SHORT:.0%} of that.")
    if got > HIGH * usual:
        return "high", (f"{got:,} rows. The median of {len(before)} earlier nights is {usual:,.0f}. "
                       f"The limit is {HIGH:.0%} of that.")
    return None


def judge(rb: Runbook, run: Run, rows: dict, accept: set[str]) -> dict[str, dict]:
    """The state in the scheduler says whether a task ended. This says whether its result can be used."""
    out: dict[str, dict] = {}
    for t in rb.tasks.values():
        if t.refresh_at:
            continue
        r = run.tasks.get(t.name)
        state = r.state if r else "none"
        bad = [n for n in t.needs if out[n]["verdict"] not in ("fine", "skipped")]
        newer = [n for n in t.needs if r and r.start and (u := run.tasks.get(n)) and u.end and u.end > r.start]
        flagged = None
        if state == "success":
            if bad:
                v = "bad_input", f"Green, but built on {_names(bad)}."
            elif newer:
                v = "old_input", f"Green, but it started before {_names(newer)} finished. It holds the older data."
            else:
                flagged = _volume(rows.get(t.name, {}), rb.run_date)
                v = flagged if flagged and t.name not in accept else ("fine", "Finished on good input.")
                if flagged and t.name in accept:
                    v = "fine", f"Count accepted by a person. {flagged[1]}"
            if t.writes == "sends" and v[0] != "fine":
                v = "sent", f"{v[1]} The file has already left."
        elif state == "failed":
            v = "failed", (r.note or "Failed. Its log has the reason.")
        elif state == "running":
            v = "running", f"Still running on {_names(bad)}, which must be redone." if bad else "Still running."
        elif state == "skipped":
            v = "skipped", "Skipped on purpose by the workflow."
        else:
            v = "not_run", f"Did not run, because of {_names(bad)}." if bad else "Did not run."
        out[t.name] = {"name": t.name, "state": state, "verdict": v[0], "why": v[1], "bad_needs": bad,
                       "note": r.note if r else "", "can_accept": bool(flagged)}
    return out


def _names(names) -> str:
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _action(t: Task, v: dict) -> tuple[str, str]:
    """What to do with a task whose result cannot be used: an action, or "stop" with the reason."""
    if v["verdict"] == "running" and not v["bad_needs"]:
        return "wait", "Let it finish."
    if t.writes is None:
        return "stop", "The runbook does not say how this task writes, so a rerun could double its rows."
    if t.writes == "sends":
        if v["verdict"] == "not_run":
            return "send", "It has not gone out yet. Send it once, after its input is right."
        return "stop", "Nobody can tell from here whether the file left. Ask the receiver before sending."
    if t.writes == "append" and v["verdict"] != "not_run":
        if not (t.table and t.batch_column):
            return "stop", ("It appends, and no batch column says which rows came from last night. "
                           "A person must remove them first.")
        return "clear_then_load", "It appends, so rows that already landed would be counted twice. Remove them first."
    if t.writes == "append":
        return "rerun", "It appends, but nothing landed last night, so it can load as it is."
    if t.writes == "merge":
        return "rerun", "Rows are matched on their key, so a rerun does not double them."
    return "rerun", "The table is replaced as a whole, so a rerun is safe."


def lay_out(rb: Runbook, jobs: dict[str, int], now: datetime, workers: int, rank: dict[str, tuple],
            running: dict[str, datetime] | None = None) -> dict[str, dict]:
    """Gives each job a start, an end and a worker. A free worker takes the ready job with the lowest rank."""
    done: dict[str, dict] = {}
    free = [now] * workers
    for name, end in (running or {}).items():
        # More tasks can be running than the reader leaves free; the extra ones do not take a worker here.
        slot = next((i for i, f in enumerate(free) if f == now), None)
        done[name] = {"start": now, "end": end, "worker": (slot if slot is not None else 0) + 1}
        if slot is not None:
            free[slot] = end
    left = [n for n in rb.tasks if n in jobs and n not in done]
    while left:
        slot = min(range(workers), key=lambda i: (free[i], i))
        ready_at = {n: max([now, *(done[x]["end"] for x in rb.tasks[n].needs if x in done)]) for n in left
                    if all(x in done or x not in jobs for x in rb.tasks[n].needs)}
        start = max(free[slot], min(ready_at.values()))
        name = min((n for n, at in ready_at.items() if at <= start), key=lambda n: rank[n])
        end = start + timedelta(minutes=jobs[name])
        done[name] = {"start": start, "end": end, "worker": slot + 1}
        free[slot] = end
        left.remove(name)
    return done


def _latest_ends(rb: Runbook, jobs: dict[str, int], deadlines: dict[str, datetime]) -> dict[str, datetime]:
    """The latest moment each job may end without making one of these reports late."""
    latest = {n: FAR for n in jobs}
    for t in reversed(list(rb.tasks.values())):
        end = deadlines.get(t.name) if t.refresh_at else latest.get(t.name)
        if end is None or end == FAR:
            continue
        begin = end if t.refresh_at else end - timedelta(minutes=jobs[t.name])
        for n in t.needs:
            if n in latest:
                latest[n] = min(latest[n], begin)
    return latest


def upstream(rb: Runbook, name: str) -> set[str]:
    seen: set[str] = set()
    todo = list(rb.tasks[name].needs)
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n)
            todo += rb.tasks[n].needs
    return seen


def make_plan(rb: Runbook, run: Run, rows: dict, now: datetime, workers: int, accept: set[str]) -> dict:
    if unknown := accept - set(rb.tasks):
        raise InputError("accept", f"There is no task {min(unknown)}.")
    clock = now
    verdicts = judge(rb, run, rows, accept)
    actions: dict[str, tuple[str, str]] = {}
    blocked: list[dict] = []
    stopped: set[str] = set()
    for name, v in verdicts.items():
        if v["verdict"] in ("fine", "skipped"):
            continue
        t = rb.tasks[name]
        if v["verdict"] == "sent":
            v["action"], v["action_why"] = "leave", "Never send it twice. Tell its owner and agree a correction."
            continue
        if held := [n for n in t.needs if n in stopped]:
            action, why = "stop", f"It waits for {_names(held)}."
        else:
            action, why = _action(t, v)
            if v["verdict"] == "running" and action != "wait" and action != "stop":
                why = "Stop it first: it is reading data that must be redone. " + why
        v["action"], v["action_why"] = action, why
        if action == "stop":
            stopped.add(name)
            blocked.append({"task": name, "why": why, "owner": t.owner})
        else:
            actions[name] = (action, why)

    jobs = {n: rb.tasks[n].minutes or GUESS_MINUTES for n in actions}
    running = {}
    for n, (action, _) in actions.items():
        if action == "wait":
            begun = run.tasks[n].start
            begun = begun.astimezone(rb.tz).replace(tzinfo=None) if begun else clock
            running[n] = max(clock + timedelta(minutes=1), begun + timedelta(minutes=jobs[n]))

    reports = [t for t in rb.tasks.values() if t.refresh_at]
    chain = {t.name: upstream(rb, t.name) for t in reports}
    due = {t.name: datetime.combine(clock.date(), t.refresh_at) for t in reports}
    touched = [t for t in reports if chain[t.name] & (set(actions) | stopped)]
    waiting = [t for t in touched if not chain[t.name] & stopped]
    index = {n: i for i, n in enumerate(rb.tasks)}

    def ready(layout, t):
        return max(layout[n]["end"] for n in chain[t.name] if n in layout)

    def attempt(kept):
        first = _latest_ends(rb, jobs, {t.name: due[t.name] for t in kept})
        later = _latest_ends(rb, jobs, {t.name: due[t.name] for t in waiting})
        layout = lay_out(rb, jobs, clock, workers, {n: (first[n], later[n], index[n]) for n in jobs}, running)
        on_time = [t for t in waiting if clock < due[t.name] and ready(layout, t) <= due[t.name]]
        lateness = sum((ready(layout, t) - clock).total_seconds() for t in waiting)
        return (sum(t.readers for t in on_time), len(on_time), -lateness), layout, on_time

    # Reports that already went out have no deadline left to keep. Of the rest, try each set to give up.
    open_ = [t for t in waiting if due[t.name] > clock]
    best = attempt(open_)
    if len(best[2]) < len(open_):
        may_go = sorted(open_, key=lambda t: t.readers)[:8]
        for size in range(1, len(may_go) + 1):
            for gone in combinations(may_go, size):
                if (new := attempt([t for t in open_ if t not in gone]))[0] > best[0]:
                    best = new
    _, layout, on_time = best

    steps = []
    for n in sorted(layout, key=lambda n: (layout[n]["start"], layout[n]["worker"], index[n])):
        action, why = actions[n]
        steps.append({"task": n, "action": action, "why": why, "worker": layout[n]["worker"], "minutes": jobs[n],
                      "start": layout[n]["start"].isoformat(), "end": layout[n]["end"].isoformat(),
                      "owner": rb.tasks[n].owner, "recovery": rb.tasks[n].recovery,
                      "commands": commands(rb, run, n, action)})

    told = []
    for t in sorted(reports, key=lambda t: t.refresh_at):
        at = due[t.name]
        went = at <= clock
        r = {"name": t.name, "does": t.does, "owner": t.owner, "readers": t.readers, "refresh_at": at.isoformat(),
             "ready": None, "spare": None}
        if t not in touched:
            r |= {"status": "fine", "advice": "Leave it alone. Its data is good."}
        elif t not in waiting:
            culprits = [b["task"] for b in blocked if b["task"] in chain[t.name] and
                        not set(rb.tasks[b["task"]].needs) & stopped]
            r |= {"status": "blocked", "advice": ("It went out on bad data. Tell its readers. " if went else
                                                  f"Hold the {at:%H:%M} refresh. ") + f"A person must decide on "
                                                 f"{_names(culprits)} first."}
        else:
            done = ready(layout, t)
            open_causes = [n for n in actions if n in chain[t.name] and verdicts[n]["verdict"] == "failed"]
            unless = f" Hold it until {_names(open_causes)} went through." if open_causes else ""
            r["ready"] = done.isoformat()
            if went:
                r |= {"status": "out", "advice": f"It went out at {at:%H:%M} on bad data. Tell its readers and "
                                                 f"refresh again at {done:%H:%M}."}
            elif t in on_time:
                spare = int((at - done).total_seconds() // 60)
                r |= {"status": "on_time", "spare": spare,
                      "advice": f"Its data is ready at {done:%H:%M}, {spare} min before the refresh." +
                               (unless or " Leave the refresh on.")}
            else:
                r |= {"status": "late", "advice": f"Hold the {at:%H:%M} refresh, or it shows wrong numbers. "
                                                  f"Refresh by hand at {done:%H:%M}."}
        told.append(r)

    given_up = [r["name"] for r in told if r["status"] == "late"]
    tasks = []
    for name, v in verdicts.items():
        t = rb.tasks[name]
        if "action" not in v:
            v["action"], v["action_why"] = "leave", ("It appends. A rerun would double good rows."
                                                     if t.writes == "append" else "A rerun would only cost time.")
        tasks.append(v | {"does": t.does, "writes": t.writes, "owner": t.owner, "needs": list(t.needs)})
    return {"now": clock.isoformat(), "workers": workers, "run_date": rb.run_date.isoformat(), "dag_id": run.dag_id,
            "tasks": tasks, "steps": steps, "blocked": blocked, "reports": told, "given_up": given_up,
            "gaps": gaps(rb, run)}


def commands(rb: Runbook, run: Run, name: str, action: str) -> str:
    if action == "wait":
        return ""
    t = rb.tasks[name]
    lines = []
    if action == "clear_then_load":
        lines.append(f"delete from {t.table} where {t.batch_column} = '{rb.run_date}';")
    at = run.logical_date or rb.run_date.isoformat()
    lines.append(f"airflow tasks clear {run.dag_id} -t '^{name.replace('.', chr(92) + '.')}$' -s '{at}' -e '{at}' -y")
    return "\n".join(lines)


def gaps(rb: Runbook, run: Run) -> list[dict]:
    out = []
    for t in rb.tasks.values():
        def add(text, t=t):
            out.append({"task": t.name, "gap": text})
        if not t.owner:
            add("No owner")
        if t.refresh_at:
            continue
        if not t.writes:
            add("Does not say how it writes")
        if t.writes == "append" and not (t.table and t.batch_column):
            add("Appends without a table and a batch column to clear")
        if not t.minutes:
            add(f"No usual duration, {GUESS_MINUTES} minutes assumed")
        if not t.recovery:
            add("No recovery note")
        r = run.tasks.get(t.name)
        if r and r.state == "success" and not (r.start and r.end):
            add("No start or end time in the run, so its order was not checked")
        if not r:
            add("Not in the run, treated as not run")
    for name, r in run.tasks.items():
        if name not in rb.tasks:
            out.append({"task": name, "gap": f"Ran last night ({r.state}) but is not in the runbook"})
    return out


PREVENT = {
    "short": "Start {0} only after the source says its day is closed, and stop the build when the count is short.",
    "high": "Check the row count of {0} before anything is built on it.",
    "old_input": "When the input of {0} is rerun by hand, clear {0} in the same step.",
    "sent": "Let {0} run only after the row counts have passed.",
}


def handover(plan: dict) -> str:
    """The note for whoever takes over, in plain Markdown."""
    clock = plan["now"][11:16]
    broken = [t for t in plan["tasks"] if t["verdict"] not in ("fine", "skipped")]
    roots = [t for t in broken if not t["bad_needs"]]
    lines = [f"# {plan['dag_id']}, load for {plan['run_date']}", "", f"Plan made at {clock}, workers: {plan['workers']}.",
             "", "## What went wrong", ""]
    lines += [f"- {t['name']}: {t['why']}" + (" Fix this first, or the rerun fails the same way."
                                              if t["verdict"] == "failed" else "") for t in roots] or ["- Nothing. No task needs a rerun."]
    if follow := [t["name"] for t in broken if t["bad_needs"]]:
        lines.append(f"- Affected by these: {_names(follow)}.")
    lines += ["", "## Rerun in this order", ""]
    lines += [f"{i}. {s['start'][11:16]} to {s['end'][11:16]} {s['task']}"
              + (": remove last night's rows, then load" if s["action"] == "clear_then_load" else
                 ": still running, wait" if s["action"] == "wait" else "")
              for i, s in enumerate(plan["steps"], 1)] or ["Nothing to rerun."]
    if plan["blocked"]:
        lines += ["", "## Needs a person first", ""]
        lines += [f"- {b['task']} ({b['owner'] or 'no owner'}): {b['why']}" for b in plan["blocked"]]
    if sent := [t for t in plan["tasks"] if t["verdict"] == "sent"]:
        lines += ["", "## Do not send again", ""]
        lines += [f"- {t['name']} ({t['owner'] or 'no owner'}): {t['action_why']}" for t in sent]
    lines += ["", "## Reports", ""]
    lines += [f"- {r['name']} ({r['owner'] or 'no owner'}): {r['advice']}" for r in plan["reports"]]
    prevent = [PREVENT[t["verdict"]].format(t["name"]) for t in broken
               if t["verdict"] in PREVENT and (t["verdict"] == "sent" or not t["bad_needs"])]
    prevent += [f"Make {s['task']} remove its own day before it loads, so a rerun is safe."
                for s in plan["steps"] if s["action"] == "clear_then_load"]
    if prevent:
        lines += ["", "## So it does not come back", ""] + [f"- {p}" for p in prevent]
    if plan["gaps"]:
        lines += ["", "## Missing in the runbook", ""] + [f"- {g['task']}: {g['gap']}" for g in plan["gaps"]]
    return "\n".join(lines) + "\n"

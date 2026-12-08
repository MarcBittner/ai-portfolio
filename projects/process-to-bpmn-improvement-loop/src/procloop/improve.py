"""Mined statistics -> evidence-backed proposals -> block-tree transforms -> before/after replay."""

import copy

from .ir import walk
from .sim import N_CASES, cycle_stats, mine, mined_fn, simulate

MIN_WAIT = 120
MIN_SHARE = 0.15
MIN_REWORK = 0.10
REPLAY_SEED = 9001


def propose(mined, proc):
    props = []
    live = {t["name"]: t for t in walk(proc["blocks"])}
    for name, m in mined["tasks"].items():
        t = live.get(name)
        if not t or m["kind"] != "user":
            continue
        if m["mean_wait"] >= MIN_WAIT and m["share_of_cycle"] >= MIN_SHARE and not t.get("esc"):
            after = int(round(m["median_wait"] / 15.0)) * 15 or 15
            props.append({
                "id": f"escalation:{t['id']}", "kind": "escalation", "task": name, "task_id": t["id"],
                "title": f"Escalate '{name}' if it waits",
                "evidence": f"mean wait {m['mean_wait']} min, p90 {m['p90_wait']} min, "
                            f"{round(100 * m['share_of_cycle'])}% of average cycle time over {m['n']} cases",
                "change": f"non-interrupting timer after {after} min that alerts a supervisor",
                "minutes": after,
                "assumption": "late work is picked up 4x faster after the alert (assumed, not measured)",
            })
        if m.get("safe_up_to") and m["decisions"] >= 30:
            props.append({
                "id": f"auto_approve:{t['id']}", "kind": "auto_approve", "task": name, "task_id": t["id"],
                "title": f"Auto-approve small cases at '{name}'",
                "evidence": f"{m['decisions']} decisions; approved at {round(100 * m['approve_rate'])}% overall, "
                            f"and at 97% or better for every amount up to {m['safe_up_to']}",
                "change": f"decision rule: amount up to {m['safe_up_to']} is approved by policy "
                          "(service task, audited); larger amounts still go to the person",
                "limit": m["safe_up_to"],
                "assumption": "the policy approves exactly what the person approved in the log",
            })
        if m["rework_rate"] >= MIN_REWORK:
            props.append({
                "id": f"completeness:{t['id']}", "kind": "completeness", "task": name, "task_id": t["id"],
                "title": f"Check completeness right after '{name}'",
                "evidence": f"{round(100 * m['rework_rate'])}% of cases came back incomplete; "
                            f"each loop adds about {m['rework_wait']} min of waiting",
                "change": "automated completeness check that sends the request back at once",
                "assumption": "the check catches 80% of the incomplete submissions (assumed, not measured)",
            })
    return props


def _find(blocks, tid):
    for i, b in enumerate(blocks):
        if b["t"] == "task" and b["id"] == tid:
            return blocks, i
        if b["t"] == "split":
            for sub in (b["then"], b["else"]):
                r = _find(sub, tid)
                if r:
                    return r
    return None


def apply(proc, p):
    new = copy.deepcopy(proc)
    holder, i = _find(new["blocks"], p["task_id"])
    task = holder[i]
    if p["kind"] == "escalation":
        task["esc"] = p["minutes"]
    elif p["kind"] == "auto_approve":
        policy = {"t": "task", "id": f"{task['id']}a", "name": "Auto-approve by policy",
                  "kind": "service", "who": "System"}
        holder[i] = {"t": "split", "id": f"{task['id']}g",
                     "cond": f"amount up to {p['limit']}", "then": [policy], "else": [task]}
    elif p["kind"] == "completeness":
        check = {"t": "task", "id": f"{task['id']}c", "name": "Check completeness",
                 "kind": "service", "who": "System", "guards": task["name"]}
        holder.insert(i + 1, check)
    return new


def replay(proc, mined, branch_p, seed=REPLAY_SEED):
    return cycle_stats(simulate(proc, mined_fn(mined), branch_p, seed, N_CASES))


def gain(before, after):
    pct = lambda a, b: round(100 * (a - b) / a, 1) if a else 0.0  # noqa: E731
    return {"mean_cycle_pct": pct(before["mean_cycle_min"], after["mean_cycle_min"]),
            "p90_cycle_pct": pct(before["p90_cycle_min"], after["p90_cycle_min"]),
            "touches_saved": round(before["human_touches"] - after["human_touches"], 2)}


def branch_from_log(events, proc):
    """Observed share of cases taking the 'then' side of each non-numeric decision."""
    out = {}
    by = {}
    for e in events:
        by.setdefault(e["case"], set()).add(e["task"])
    for b in _splits(proc["blocks"]):
        names = {t["name"] for t in walk(b["then"])}
        if not names or any(c in b["cond"] for c in ("above", "up to")):
            continue
        out[b["cond"].lower()] = sum(bool(names & s) for s in by.values()) / len(by)
    return out


def _splits(blocks):
    for b in blocks:
        if b["t"] == "split":
            yield b
            yield from _splits(b["then"])
            yield from _splits(b["else"])


def full_loop(proc, truth, seed=4242):
    """Log -> mine -> propose -> apply all -> replay. Used by the eval."""
    from .sim import truth_fn
    events = simulate(proc, truth_fn(truth), truth["branch"], seed, truth_mode=True)
    mined = mine(events)
    bp = branch_from_log(events, proc)
    props = propose(mined, proc)
    after = proc
    for p in props:
        after = apply(after, p)
    return events, mined, props, replay(proc, mined, bp), replay(after, mined, bp), after

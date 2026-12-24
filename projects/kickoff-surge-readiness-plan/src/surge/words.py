"""Turns results into the sentences the screen and the brief show."""
from __future__ import annotations

from .model import UNITS, Service, World, clock, day_label, up
from .plan import Change, Plan, decision_days, start_by, status
from .simulate import Night, curve

LEVEL = {"holds": 0, "spends": 1, "breaks": 2}


def minutes(x: float) -> str:
    n = max(1, int(x + 0.5)) if x else 0
    return f"{n} minute" + ("" if n == 1 else "s")


def moment(d) -> str:
    return f"{day_label(d)}, {clock(d.hour * 60 + d.minute)}"


def reason(world: World, s: Service, cause: str, turnout: float) -> str:
    peak = up(max(curve(s.signal, world.waves, turnout)) / s.per_pod)
    p = world.policy
    if cause == "max":
        return f"It is at its maximum of {s.max} pods and the peak needs {peak}."
    if cause == "db":
        d = next(d for d in world.databases if d.name == s.db)
        users = " and ".join(x.name for x in world.services if x.db == s.db)
        return (f"Pods start but get no database connection: {d.name} has {d.max_connections - p.db_reserved:,} to give "
                f"and {users} ask for more.")
    if cause == "quota":
        return (f"New pods wait for nodes that cannot come: the account quota of {world.cluster.quota:,} vCPU is used up, "
                f"{p.vcpu_elsewhere:,} of it outside this cluster.")
    if cause == "node-max":
        return f"New pods wait for nodes that cannot come: the node group stops at {world.cluster.node_max} nodes."
    wait = (p.node_ready_s + s.ready_s) / 60
    return (f"The autoscaler is behind the ramp: a new pod on a new node takes {wait:.1f} minutes, and the CPU it watches "
            "cannot show the people already turned away.")


def service_row(world: World, night: Night, s: Service, turnout: float) -> dict:
    o = night[s.name]
    causes = sorted(o.causes.items(), key=lambda kv: -kv[1])
    return {
        "name": s.name, "cls": s.cls, "priority": s.priority, "status": status(world, night, s), "paused": s.paused,
        "unit": UNITS.get(s.signal or "", ""), "bad": round(o.bad_minutes, 2), "left": round(s.budget_left, 1),
        "allowed": round(world.allowed(s), 1), "slo": s.slo, "first": clock(o.first_bad) if o.first_bad else None,
        "turned_away": round(o.turned_away),
        "reasons": [{"cause": c, "minutes": round(m, 2), "text": reason(world, s, c, turnout)} for c, m in causes],
        "timeline": {"needed": [p.needed for p in o.timeline], "ready": [p.ready for p in o.timeline],
                     "short": [p.short for p in o.timeline]},
    }


def verdict(world: World, rows: list[dict]) -> dict:
    day = day_label(world.day)
    live = [r for r in rows if r["unit"]]
    worst = max(live, key=lambda r: (LEVEL[r["status"]], r["priority"], r["bad"] - r["left"]))
    if worst["status"] == "holds":
        return {"level": "holds", "title": f"Ready for {day}", "text": "Every service serves every minute of the evening."}
    if worst["status"] == "spends":
        used = [r for r in live if r["bad"]]
        spent = ", ".join(f"{r['name']} {minutes(r['bad'])} of {int(r['left'] + 0.5)} left" for r in used)
        return {"level": "spends", "title": f"Ready for {day}, and it spends error budget", "text": f"Bad minutes: {spent}."}
    broken = sorted((r for r in live if r["status"] == "breaks"), key=lambda r: (-r["priority"], r["left"] - r["bad"]))
    text = " ".join(f"{r['name']} turns people away for {minutes(r['bad'])}, first at {r['first']}; its error budget has "
                    f"{int(r['left'] + 0.5)} left."
                    for r in broken[:3])
    return {"level": "breaks", "title": f"Not ready for {day}", "text": text}


KIND = {
    "max": "Raise the maximum of {t} from {b} to {a} pods",
    "cap": "Hold {t} at {a} pods instead of {b}",
    "prewarm": "Keep at least {a} pods of {t} running from {s} to {e}",
    "pause": "Pause {t} for the evening",
    "pool": "Cut the connection pool of {t} from {b} to {a} a pod",
    "db-connections": "Raise max_connections of {t} from {b} to {a}, with a reboot",
    "node-max": "Let the node group {t} grow to {a} nodes instead of {b}",
    "quota": "Raise the vCPU quota from {b} to {a}",
}
GROUP = {
    "max": "raising maximums", "cap": "holding a service back", "prewarm": "scheduled minimums", "pause": "pausing batch work",
    "pool": "cutting connection pools", "db-connections": "raising max_connections", "node-max": "a larger node group",
    "quota": "a vCPU quota increase",
}


def change_title(c: Change) -> str:
    f = c.floor
    return KIND[c.kind].format(t=c.target, b=f"{c.before:,}", a=f"{c.after:,}", s=f and clock(f.start), e=f and clock(f.end))


def change_why(world: World, new: World, c: Change) -> str:
    if c.kind == "cap":
        above = [s.name for s in world.services if s.signal and s.priority > new.service(c.target).priority]
        return f"It would take the last nodes from {', '.join(above)}, which matter more."
    if c.kind == "pause":
        s = world.service(c.target)
        return f"Frees {s.min * s.cpu // 1000:,} vCPU. Its work waits until someone turns it back on after the last game."
    if c.kind == "prewarm":
        s = world.service(c.target)
        return (f"The normal minimum is {s.min}. The wave arrives in 15 minutes and new pods on new nodes need "
                f"{(world.policy.node_ready_s + s.ready_s) / 60:.1f}.")
    if c.kind == "pool":
        s = new.service(c.target)
        return f"{s.pool} is the measured need at full load. The rest are connections other pods cannot get."
    if c.kind == "db-connections":
        return "More pods need more connections than the database hands out."
    if c.kind == "quota":
        return "All services at their peak need more vCPU than the account may run."
    if c.kind == "node-max":
        return "All services at their peak need more nodes than the group may start."
    return f"The peak with {world.policy.headroom:.0%} headroom needs {c.after} pods."


def skipped(c: Change) -> str:
    k = c.if_skipped
    if not k or k["bad"] <= 0:
        return "Protects the headroom, not the expected night."
    return f"{k['service']}: {minutes(k['bad'])} more of people turned away"


def plan_rows(world: World, plan: Plan, day: int) -> tuple[list[dict], list[dict]]:
    now = decision_days(world)[day]
    changes = [{
        "id": c.id, "kind": c.kind, "title": change_title(c), "why": change_why(world, plan.world, c),
        "owner": world.policy.levers[c.lever].owner, "start_by": moment(start_by(world, c.lever)),
        "today": start_by(world, c.lever).date() == now.date(), "skipped": skipped(c)} for c in plan.changes]
    closed, seen = [], set()
    for c in plan.closed:
        if c.reason == "late":
            if c.kind in seen:
                continue
            seen.add(c.kind)
            lever = {"max": "autoscaling", "prewarm": "autoscaling", "cap": "autoscaling"}.get(c.kind, c.kind)
            closed.append({"id": c.id, "reason": "late", "title": GROUP[c.kind][0].upper() + GROUP[c.kind][1:],
                           "text": f"had to start by {moment(start_by(world, lever))}"})
    return changes, closed


def brief(world: World, new: World, before: dict, after: dict, changes: list[dict], closed: list[dict]) -> str:
    games = sum(w.games for w in world.waves)
    lines = [f"Game night {day_label(world.day)}: {games:,} live games, first kickoff {clock(world.waves[0].at)}.",
             f"As the files stand: {before['verdict']['title']}. {before['verdict']['text']}",
             f"With the plan: {after['verdict']['title']}. {after['verdict']['text']}",
             (f"Cluster cost for the evening: ${after['cost']:,.0f} (${after['cost_per_game']:.3f} a game), "
             f"against ${before['cost']:,.0f} as the files stand."),
             f"The plan holds up to {after['holds_to']}% of the expected turnout."]
    if changes:
        lines.append("Changes:")
        lines += [f"- {c['title']}. {c['owner']}, start by {c['start_by']}." for c in changes]
    lines += [f"No longer possible: {c['title'][0].lower() + c['title'][1:]}, {c['text']}." for c in closed]
    return "\n".join(lines)

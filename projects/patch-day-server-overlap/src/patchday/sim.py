"""Walk through patch day in five-minute steps and count who has no server."""

import math

from .files import STEP

# Kube-reserved CPU per node in millicores, from the AKS documentation.
RESERVED_CPU = ((1, 60), (2, 100), (4, 140), (8, 180), (16, 260), (32, 420), (64, 740))

# Agones adds its own sidecar to each game server. This is the CPU request of its Helm default.
SIDECAR_CPU = 30


def whole(x):
    """Round up, but not for the tiny remainder that decimal shares leave behind."""
    return math.ceil(round(x, 6))


def servers_per_node(plan):
    """How many match servers fit on one node after AKS has taken its share. Returns the count and what limits it."""
    reserved = next((m for c, m in reversed(RESERVED_CPU) if plan.cores >= c), 60)
    total_mi = plan.vm_memory_gib * 1024
    memory = total_mi - min(20 * plan.max_pods + 50, total_mi * 0.25) - 100
    need_cpu = max(plan.old.cpu_m, plan.new.cpu_m) + SIDECAR_CPU
    need_memory = max(plan.old.memory_mi, plan.new.memory_mi)
    limits = {
        "CPU": int((plan.cores * 1000 - reserved - plan.daemonset_m) // need_cpu),
        "memory": int(memory // need_memory),
        "max_pods": plan.max_pods,
    }
    by = min(limits, key=limits.get)
    return max(0, limits[by]), by


def online(plan, minute):
    """Players on a normal day at this minute, on a straight line between the hourly values."""
    t = plan.start.hour * 60 + plan.start.minute + minute
    h, part = divmod(t / 60, 1)
    a, b = plan.by_hour[int(h) % 24], plan.by_hour[(int(h) + 1) % 24]
    return a + (b - a) * part


def on_new(platform, minute):
    """Share of a platform's players whose client is the new build."""
    since = minute - platform.live
    if since < 0:
        return 0.0
    return 1.0 if platform.within == 0 else min(1.0, since / platform.within)


def replicas(fleet, busy):
    """What the buffer autoscaler asks for. A percentage buffer is a share of all replicas."""
    if isinstance(fleet.buffer, str):
        want = whole(busy / (1 - float(fleet.buffer[:-1]) / 100))
    else:
        want = busy + fleet.buffer
    return max(fleet.low, min(fleet.high, want))


def last_old_client(plan):
    return max(p.live + p.within for p in plan.platforms)


def earliest_retirement(plan):
    """When nobody can start a match on the old build any more. Running matches finish on their own."""
    return last_old_client(plan)


def simulate(plan):
    steps = range(0, plan.minutes + 1, STEP)
    per_node, limited_by = servers_per_node(plan)
    by_quota = max(0, (plan.vcpu_limit - plan.vcpu_others) // plan.cores)
    nodes_max = min(plan.max_nodes, by_quota)
    slots = nodes_max * per_node
    tail = plan.match_minutes

    def split(minute):
        """Players that need the old and the new build at a minute."""
        base = online(plan, minute)
        old = new = 0.0
        for p in plan.platforms:
            share = on_new(p, minute)
            here = base * p.share * (plan.returning if minute >= p.live else 1.0)
            old += here * (1 - share)
            new += here * share
        return old, new

    def retired(minute):
        return plan.retire_at is not None and minute >= plan.retire_at

    # Matches that began before the window still run in its first minutes.
    history = {m: split(m) for m in range(-math.ceil(tail / STEP) * STEP, plan.minutes + 1, STEP)}
    rows = []
    for m in steps:
        old, new = history[m]
        locked = 0.0
        if retired(m) and old > 0:
            if plan.compatible:
                new, old = new + old, 0.0
            else:
                locked, old = old, 0.0
        old_need, new_need = whole(old / plan.match_players), whole(new / plan.match_players)
        # The last matches on the old build may have started one full match length ago.
        started = [history[k][0] for k in range(m, m - tail, -STEP) if not retired(k)]
        old_busy = max([old_need, *(whole(x / plan.match_players) for x in started)]) if not (
            retired(m) and plan.retire_how == "delete") else 0
        old_want = max(old_busy, 0 if retired(m) else replicas(plan.old, old_busy))
        new_want = replicas(plan.new, new_need)
        old_short, new_short = max(0, old_busy - max(old_want, 0)), max(0, new_need - new_want)
        # Servers with players are placed first, then spares, up to the last node.
        busy = old_busy - old_short + new_need - new_short
        no_room = max(0, busy - slots)
        waiting = (old_short + new_short + no_room) * plan.match_players
        want = old_want + new_want
        rows.append({
            "t": m, "old": old_busy - old_short, "new": new_need - new_short, "spare": max(0, min(want, slots) - busy),
            "want": want, "new_ready": min(new_want, new_need + max(0, slots - busy)), "nodes": min(nodes_max, max(plan.min_nodes, math.ceil(want / per_node))) if per_node else 0,
            "locked": round(locked), "waiting": min(round(old + new), waiting),
            "playing": round(old + new),
        })
    cut = _cut_matches(plan, rows, history, by_quota)
    return {"rows": rows, "per_node": per_node, "limited_by": limited_by, "slots": slots, "nodes_max": nodes_max,
            "by_quota": by_quota, "cut": cut}


def _cut_matches(plan, rows, history, by_quota):
    """Matches that end early, and node updates that cannot finish."""
    out = []
    if plan.retire_at is not None and plan.retire_how == "delete" and 0 <= plan.retire_at <= plan.minutes:
        # Deleting a Fleet deletes its game servers through ownership, allocated ones included.
        before = [history[k][0] for k in history if plan.retire_at - plan.match_minutes < k < plan.retire_at]
        n = round(max(before, default=0))
        if n:
            out.append({"kind": "delete", "at": plan.retire_at, "players": n})
    for a, b in plan.maintenance:
        at = max(0, a)
        fleets = [f for f in (plan.old, plan.new) if f.evictable and f.grace_minutes < plan.match_minutes]
        during = [r for r in rows if at <= r["t"] < b]
        players = max(min(r["playing"], sum((r["old"] if f is plan.old else r["new"]) * plan.match_players for f in fleets))
                      for r in during)
        if players:
            out.append({"kind": "evicted", "at": at, "until": b, "players": players})
        guarded = [f for f in (plan.old, plan.new) if not f.evictable or f.grace_minutes >= plan.match_minutes]
        if not guarded or not any(r["playing"] for r in during):
            continue
        # A protected node is emptied by waiting for its matches. Azure replaces the pool in rounds of `surge` extra nodes.
        nodes = during[0]["nodes"]
        surge = whole(nodes * int(plan.surge[:-1]) / 100) if plan.surge.endswith("%") else int(plan.surge)
        minutes = math.ceil(nodes / max(1, surge)) * plan.match_minutes
        found = {"at": at, "until": b, "players": 0, "nodes": nodes, "surge": surge, "minutes": minutes}
        if plan.drain_minutes < plan.match_minutes:
            out.append({"kind": "stalled", **found})
        elif nodes + surge > by_quota:
            out.append({"kind": "no-surge", **found})
        elif minutes > b - a:
            out.append({"kind": "overrun", **found})
    return out


def rush(plan, result):
    """The step at which the new build needs the most servers beyond those that stood ready five minutes before."""
    found = None
    for before, now in zip(result["rows"], result["rows"][1:], strict=False):
        missing = now["new"] - before["new_ready"]
        if missing > 0 and not now["waiting"] and (found is None or missing > found["need"] - found["ready"]):
            found = {"at": now["t"], "need": now["new"], "ready": before["new_ready"], "old": now["old"]}
    return found


def nodes_needed(plan, result):
    """Nodes that hold every server the fleets ask for at the worst minute."""
    peak = max(r["want"] for r in result["rows"])
    return math.ceil(peak / result["per_node"]) if result["per_node"] else 0


def nodes_for_players(plan, result):
    peak = max(r["old"] + r["new"] for r in result["rows"])
    return math.ceil(peak / result["per_node"]) if result["per_node"] else 0

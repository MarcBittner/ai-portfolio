"""Turns a rehearsal into the sentences, rows and bars that the page and the command line show."""
import math

from .model import Cluster, Params
from .roll import Rehearsal, Result, bits, broker_rates, topic_fixes, usable_levers

TERRAFORM_UPDATE_TIMEOUT_S = 3600


def span(s: float) -> str:
    if math.isinf(s):
        return "until someone steps in"
    s = round(s)
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    if h:
        return f"{h} h {m} min" if m else f"{h} h"
    return f"{m} min {sec} s" if m and sec else f"{m} min" if m else f"{sec} s"


def clock(s: float) -> str:
    s = round(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def size(mb: float) -> str:
    if math.isinf(mb):
        return "more data every second"
    return f"{mb / 1000:,.1f} GB" if mb >= 1000 else f"{mb:,.0f} MB"


def many(n: int, one: str, more: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def names(ids, word="broker") -> str:
    ids = [str(i) for i in ids]
    if len(ids) == 1:
        return f"{word} {ids[0]}"
    return f"{word}s {', '.join(ids[:-1])} and {ids[-1]}"


def _num(x: float | None) -> float | None:
    return None if x is None or math.isinf(x) else round(x, 2)


def check(cluster: Cluster, params: Params, levers: frozenset[str]) -> dict:
    if not cluster.moving:
        return _nothing_moves(cluster)
    rehearsal = Rehearsal(cluster, params, levers)
    r, verdict, orders = rehearsal.rehearse()
    hit = [o for o in r.topics.values() if o.refused_s]
    counts = rehearsal.counts_by_span(r.spans)
    finite = [t for t in (r.in_sync_at, *r.group_end.values(), *(e.t for e in r.events)) if t is not None]
    end = max(finite, default=0) or 1
    return {
        "verdict": verdict,
        "headline": _headline(verdict, rehearsal, r),
        "reasons": _reasons(rehearsal, r),
        "warnings": _warnings(rehearsal, r),
        "orders": orders,
        "order": list(r.order),
        "refused_partitions": sum(o.partitions for o in hit),
        "partitions": len(cluster.partitions),
        "longest_s": _num(max((o.longest_s for o in hit), default=0)),
        "offline_s": _num(max((o.offline_s for o in hit), default=0)),
        "refused_mb": _num(r.refused_mb),
        "budget_pct": _num(rehearsal.budget_pct(r)),
        "takes_s": _num(r.in_sync_at),
        "end_s": end,
        "groups": [{"name": g.name, "change": g.change, "action": g.action, "nodes": g.nodes,
                    "start": _num(r.group_start.get(g.name)), "end": _num(r.group_end.get(g.name)),
                    "failed": any(f.group == g.name for f in r.failed),
                    "brokers": [b.id for b in cluster.brokers if b.group == g.name]} for g in cluster.groups],
        "brokers": _bars(rehearsal, r, end),
        "spans": [{"from": a, "to": min(b, end), "ready": up.bit_count(), "refused": c[0], "offline": c[1]}
                  for (a, b, up, _), c in zip(r.spans, counts, strict=True) if a < min(b, end)],
        "events": _events(rehearsal, r, counts),
        "focus": _focus(rehearsal, r),
        "topics": _topics(cluster, rehearsal, r),
        "levers": usable_levers(cluster),
        "notes": cluster.notes,
    }


def _nothing_moves(cluster: Cluster) -> dict:
    changed = ", ".join(g.name for g in cluster.groups)
    text = (f"The plan rolls {changed}, and no broker runs on those nodes." if changed
            else "The plan starts no node roll.")
    return {"verdict": "go", "headline": "No Kafka broker moves in this change.",
            "reasons": [{"kind": "ok", "text": text, "fix": None}], "warnings": [], "orders": None, "groups": [], "brokers": [],
            "spans": [], "events": [], "focus": 0, "topics": [], "levers": [], "notes": cluster.notes, "order": [],
            "refused_partitions": 0, "partitions": len(cluster.partitions), "longest_s": 0, "offline_s": 0,
            "refused_mb": 0, "budget_pct": 0, "takes_s": 0, "end_s": 0}


def _headline(verdict: str, rehearsal: Rehearsal, r: Result) -> str:
    total = len(rehearsal.cluster.partitions)
    if verdict == "go":
        return f"Kafka keeps taking writes. All brokers are on new nodes and in sync after {span(r.in_sync_at)}."
    if rehearsal.cluster.blockers or rehearsal.broken_before:
        return "The cluster is not healthy enough to start."
    if r.stuck:
        return f"{names(r.stuck).capitalize()} cannot come back after the drain."
    if r.never_in_sync:
        return f"{names(r.never_in_sync).capitalize()} {'never catches' if len(r.never_in_sync) == 1 else 'never catch'} up, so the roll cannot finish."
    fragile = {old.topic for old, new in topic_fixes(rehearsal.cluster) if old != new}
    hit = [o for o in r.topics.values() if o.refused_s]
    if r.failed and all(o.topic in fragile for o in hit):
        moved = len({e.broker for e in r.events if e.kind in ("evict", "kill")})
        return (f"EKS stops the update of {r.failed[0].group} after a {span(rehearsal.params.drain_timeout_s)} wait. "
                f"{moved} of {len(rehearsal.cluster.moving)} brokers are on new nodes.")
    if r.killed and not hit:
        return f"Kafka keeps taking writes, but EKS ends {names(r.killed)} before the others are in sync."
    longest = span(max((o.longest_s for o in hit), default=0))
    if len(hit) == 1:
        return f"{hit[0].topic} refuses writes for up to {longest} at a stretch."
    return f"{sum(o.partitions for o in hit):,} of {total:,} partitions refuse writes at some point, for up to {longest} at a stretch."


def _reasons(rehearsal: Rehearsal, r: Result) -> list[dict]:
    c, p, out = rehearsal.cluster, rehearsal.params, []

    usable = [x for x in usable_levers(c) if x not in rehearsal.levers]

    def add(kind: str, text: str, *fixes: str):
        out.append({"kind": kind, "text": text, "fix": next((f for f in fixes if f in usable), None)})

    for text in c.blockers:
        add("before", text)
    if rehearsal.broken_before:
        add("before", f"{many(rehearsal.broken_before, 'partition')} already had a copy out of sync before the roll. "
                      "Bring the copies back first: the next drain removes one more.")
    for b in c.brokers:
        if b.id in r.stuck and b.local_volume:
            add("stuck", f"Broker {b.id} keeps its data on a volume that is tied to node {b.node}. "
                         "The pod stays Pending on every other node.")
        elif b.id in r.stuck:
            add("stuck", f"Broker {b.id} has no node to return to when the change ends.")
    for f in r.failed:
        pods = [next(b for b in c.brokers if b.id == i) for i in f.waiting]
        done = sum(1 for d in {b.node for b in c.brokers if b.group == f.group} if d not in r.order[r.order.index(f.node):]
                   and any(e.node == d for e in r.events if e.kind in ("evict", "kill")))
        two = any(len(b.pdbs) > 1 for b in pods)
        why = ("two disruption budgets select the same pod, and Kubernetes then refuses each eviction"
               if two else "the other brokers had to catch up first" if "wait_isr" in rehearsal.levers else
               "the disruption budget did not let it go")
        add("failed", f"EKS gives a drain {span(p.drain_timeout_s)}. {names(f.waiting).capitalize()} waited longer: {why}. "
                      f"The update of {f.group} stops with PodEvictionFailure"
                      + (", with old and new nodes mixed." if done else "."), *(() if two else ("serial",)))
    if r.never_in_sync:
        rate = broker_rates(c, c.partitions, p.load_pct)
        for b in r.never_in_sync:
            add("slow", f"Broker {b} can store {p.catchup_mbps:g} MB/s and gets {rate[b]:.0f} MB/s of new data. "
                        "It falls further behind.")
    idle = [g for g in r.never_started if not any(f.group == g for f in r.failed)]
    if idle:
        add("idle", f"{', '.join(idle)} would not start.")
    hit = [o for o in r.topics.values() if o.refused_s]
    fragile = {old.topic for old, new in topic_fixes(c) if old != new}
    clash = [o for o in hit if o.topic not in fragile]
    if clash:
        offline = sum(o.partitions for o in clash if o.offline_s)
        fall = f"{many(sum(o.partitions for o in clash), 'partition')} then {'falls' if sum(o.partitions for o in clash) == 1 else 'fall'} " \
               "below min.insync.replicas" + (f", and {offline:,} of them have no leader for a time." if offline else ".")
        deleted = any(g.action != "roll" for g in c.groups)
        add("clash", f"{_why_clash(rehearsal, r)} {fall}", *(("serial", "wait_isr") if deleted else ("wait_isr", "no_force", "serial")))
    elif r.killed:
        deleted = any(g.action != "roll" for g in c.groups)
        wait = p.delete_timeout_s if deleted else p.drain_timeout_s
        add("killed", f"{names(r.killed).capitalize()} waited longer than the {span(wait)} EKS gives this drain, and {'was' if len(r.killed) == 1 else 'were'} "
                      "then stopped by force. Until the copies are back, one more fault can stop writes. A broker that is cut "
                      "off also checks its log at the next start, which takes longer than entered.", "no_force")
    for o in hit:
        if o.topic in fragile:
            part = next(x for x in c.partitions if x.topic == o.topic)
            add("topic", f"{o.topic} has {many(len(part.replicas), 'copy', 'copies')} and needs {part.min_isr} in sync. "
                         "It refuses writes whenever one of its brokers restarts, in whatever order you roll.", "fix_topics")
    if hit and not r.stuck:
        longest = max(o.longest_s for o in hit)
        pct = rehearsal.budget_pct(r)
        if longest > p.delivery_timeout_s:
            add("timeout", f"Producers retry for {span(p.delivery_timeout_s)} (delivery.timeout.ms). "
                           f"The longest refusal is {span(longest)}, so they give up and return errors.")
        else:
            add("retry", f"The longest refusal is {span(longest)}. Producers retry for {span(p.delivery_timeout_s)}, "
                         "so they see a delay and no error.")
        if not math.isinf(pct):
            left = 100 - p.budget_used_pct
            add("budget", f"The refused writes come to {size(r.refused_mb)}. That is {pct:,.1f}% of the 30 day budget at "
                          f"{p.slo_pct:g}%, and {left:g}% is left.")
    if not out:
        add("ok", "No partition falls below min.insync.replicas in any of the node orders tried, "
                  "and no drain waits as long as EKS allows.")
    return out


def _why_clash(rehearsal: Rehearsal, r: Result) -> str:
    """What lets a second broker leave too early, in the roll that is shown."""
    p = rehearsal.params
    killed = {e.group for e in r.events if e.kind == "kill"}
    actions = {g.name: g for g in rehearsal.cluster.groups}
    if any(actions[g].action != "roll" for g in killed):
        return (f"The plan deletes the node group. EKS gives its drain {span(p.delete_timeout_s)}, then ends the nodes. "
                "The disruption budget cannot hold them.")
    if killed:
        return (f"The force flag is set. After {span(p.drain_timeout_s)} EKS stops the waiting brokers, "
                "whatever the disruption budget says.")
    if not all(b.pdbs for b in rehearsal.cluster.moving):
        return "No disruption budget covers the brokers, so their nodes drain at the same time."
    return (f"The disruption budget counts Ready pods. A broker is Ready {span(p.start_s)} after it stopped, but its "
            "copies still have to catch up. The budget lets the next one go too early.")


def _warnings(rehearsal: Rehearsal, r: Result) -> list[str]:
    out, p = [], rehearsal.params
    short = [b.id for b in rehearsal.cluster.moving if b.grace_s is not None and b.grace_s < p.stop_s]
    if short:
        out.append(f"{names(short).capitalize()} may take {span(p.stop_s)} to stop, but the pod is killed sooner "
                   "(terminationGracePeriodSeconds). The restart then includes log recovery and takes longer than entered.")
    for g, end in r.group_end.items():
        took = end - r.group_start[g]
        if took > TERRAFORM_UPDATE_TIMEOUT_S:
            out.append(f"The update of {g} takes {span(took)}. Terraform stops waiting after "
                       "60 min unless the resource sets a longer update timeout.")
    return out


def _bars(rehearsal: Rehearsal, r: Result, end: float) -> list[dict]:
    rows, bit_of = [], bits(rehearsal.cluster)
    for b in sorted(rehearsal.cluster.brokers, key=lambda b: (b.zone, b.id)):
        segs: list[dict] = []
        for start, stop, up, sync in r.spans:
            bit = bit_of[b.id]
            state = "down" if not up & bit else "sync" if sync & bit else "behind"
            stop = min(stop, end)
            if segs and segs[-1]["state"] == state:
                segs[-1]["to"] = stop
            elif stop > start:
                segs.append({"from": start, "to": stop, "state": state})
        rows.append({"id": b.id, "pod": b.pod, "zone": b.zone, "group": b.group, "segments": segs})
    return rows


def _events(rehearsal: Rehearsal, r: Result, counts) -> list[dict]:
    total, out = len(rehearsal.cluster.brokers), []
    gated = "wait_isr" in rehearsal.levers
    at = {s[0]: c for s, c in zip(r.spans, counts, strict=True) if s[1] > s[0]}
    for e in r.events:
        refused, offline = at.get(e.t, (0, 0))
        late = {b: mb for b, mb in e.behind.items() if b != e.broker}
        lag = ", ".join(f"broker {b} is still {size(mb)} behind" for b, mb in sorted(late.items()))
        if e.kind == "evict":
            before = e.ready + 1
            if gated:
                text = f"All copies are in sync, so the gate opens. Broker {e.broker} leaves {e.node}."
            elif lag:
                text = (f"The disruption budget sees {before} of {total} pods Ready and lets broker {e.broker} go. "
                        f"But {lag}.")
            else:
                text = f"{before} of {total} pods are Ready. Broker {e.broker} leaves {e.node}."
        elif e.kind == "kill":
            text = f"Time is up for {e.node}. Broker {e.broker} is stopped, whatever the budget says."
        elif e.kind == "ready":
            mb = e.behind.get(e.broker, 0)
            text = (f"Broker {e.broker} is Ready for Kubernetes. Its copies are {size(mb)} behind." if mb
                    else f"Broker {e.broker} is Ready and in sync.")
        elif e.kind == "sync":
            text = f"Broker {e.broker} has caught up and rejoins the in-sync replicas."
        elif e.kind == "fail":
            text = f"The drain of {e.node} ran out of time. EKS stops the update of {e.group}: PodEvictionFailure."
        else:
            text = f"{e.group} is done."
        out.append({"t": e.t, "clock": clock(e.t), "kind": e.kind, "broker": e.broker, "group": e.group, "text": text,
                    "ready": e.ready, "total": total, "refused": refused, "offline": offline})
    return out


def _focus(rehearsal: Rehearsal, r: Result) -> int:
    """The event to show first: the clash, else the failed drain, else the first refused write."""
    fragile = {old.topic for old, new in topic_fixes(rehearsal.cluster) if old != new}
    clash = [o.first_t for o in r.topics.values() if o.first_t is not None and o.topic not in fragile]
    other = [o.first_t for o in r.topics.values() if o.first_t is not None]
    kills = [e.t for e in r.events if e.kind == "kill"]
    at = min(clash or [f.t for f in r.failed] or other or kills, default=0)
    last = [i for i, e in enumerate(r.events) if abs(e.t - at) < 1e-6]
    return next((i for i in last if r.events[i].kind in ("evict", "kill", "fail")), last[0] if last else 0)


def _topics(cluster: Cluster, rehearsal: Rehearsal, r: Result) -> list[dict]:
    new = {p.topic: p for p in rehearsal.cluster.partitions}
    fragile = {old.topic for old, fix in topic_fixes(rehearsal.cluster) if old != fix}
    counts: dict[str, int] = {}
    for p in cluster.partitions:
        counts[p.topic] = counts.get(p.topic, 0) + 1
    rows = []
    for t, o in r.topics.items():
        rows.append({
            "topic": t, "partitions": counts[t], "copies": len(new[t].replicas), "min_isr": new[t].min_isr,
            "mbps": round(cluster.rates.get(t, 0) * rehearsal.params.load_pct / 100, 2), "hit": o.partitions,
            "refused_s": _num(o.refused_s), "longest_s": _num(o.longest_s), "offline_s": _num(o.offline_s),
            "refused_mb": _num(o.refused_mb), "fragile": t in fragile,
        })
    return sorted(rows, key=lambda x: (-(x["refused_mb"] if x["refused_mb"] is not None else 1e18), -x["hit"], -x["mbps"]))

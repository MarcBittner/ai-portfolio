"""Made-up services and proposed cost cuts. Every verdict comes from the rules here."""
import hashlib

SERVICES = {
    "api": dict(name="Pipeline API", cloud="GCP (GKE)", cost=18400, peak=42, replicas=6, zones=3, budget=71, stateful=False),
    "runners": dict(name="Job runners", cloud="AWS", cost=31200, peak=38, replicas=12, zones=3, budget=64, stateful=False),
    "sandbox": dict(name="Agent sandboxes", cloud="GCP (GKE)", cost=14800, peak=22, replicas=4, zones=2, budget=18, stateful=False),
    "db": dict(name="Metadata database (Postgres)", cloud="GCP", cost=9600, peak=35, replicas=2, zones=2, budget=88, stateful=True),
    "analytics": dict(name="Analytics store", cloud="AWS", cost=12700, peak=51, replicas=3, zones=3, budget=55, stateful=True),
    "logs": dict(name="Audit and customer logs", cloud="Azure", cost=7900, peak=30, replicas=3, zones=3, budget=92, stateful=True),
}
RETENTION_FLOOR = 365


def _cut(id, service, title, saving, watch, capacity=1.0, replicas=None, zones=None, spot=False,
         retention=None, reversible=True):
    return dict(id=id, service=service, title=title, saving=saving, watch=watch, capacity=capacity,
                replicas=replicas, zones=zones, spot=spot, retention=retention, reversible=reversible)


CUTS = [
    _cut("api-size", "api", "Move the API to machines 30% smaller", 4300,
         "p95 latency up 20% for 15 minutes: go back to the old machine size", capacity=0.7),
    _cut("api-replicas", "api", "Run the API on 4 copies instead of 6", 3000,
         "peak CPU over the limit: add the two copies again", capacity=4 / 6, replicas=4),
    _cut("preview-idle", "sandbox", "Delete preview sandboxes idle for 4 hours", 2100,
         "users ask for a lost preview twice in a week: raise the idle time to 24 hours"),
    _cut("sandbox-pool", "sandbox", "Halve the warm sandbox pool", 4800,
         "start time over 10 seconds: restore the pool", capacity=0.5, replicas=2),
    _cut("runners-spot", "runners", "Move job runners to spot machines", 11500,
         "more than 2% of jobs retried in a day: move back to on-demand", spot=True),
    _cut("db-standby", "db", "Turn off the database standby", 3900,
         "not applicable", replicas=1, zones=1),
    _cut("db-commit", "db", "Buy a one-year committed discount for the database", 2300,
         "it cannot be taken back, so review the database size first", reversible=False),
    _cut("analytics-nodes", "analytics", "Shrink the analytics store from 3 nodes to 2", 4200,
         "query time doubles: add the third node", capacity=2 / 3, replicas=2, zones=2),
    _cut("log-retention", "logs", "Keep audit logs 30 days instead of 400", 5100,
         "not applicable", retention=30, reversible=False),
]
BY_ID = {c["id"]: c for c in CUTS}


class Refused(ValueError):
    pass


def facts(edits):
    out = {k: dict(v) for k, v in SERVICES.items()}
    for sid, change in edits.items():
        if sid not in out:
            raise Refused(f"services: there is no service called {sid!r}.")
        out[sid].update(change)
    return out


def check(cut, service, others, growth, limit, agent_limit):
    """The verdict on one cut, given the other cuts already planned for the same service."""
    group = others + [cut]
    capacity = 1.0
    for c in group:
        capacity *= c["capacity"]
    peak = round(service["peak"] * (1 + growth / 100) / capacity)
    replicas = min([service["replicas"]] + [c["replicas"] for c in group if c["replicas"] is not None])
    zones = min([service["zones"]] + [c["zones"] for c in group if c["zones"] is not None])
    together = " together with the cuts already in the plan" if others else ""
    stop = []
    if peak > limit:
        stop.append(f"Peak load would be {peak}%{together}. The limit is {limit}%.")
    if replicas < 2:
        stop.append("Only one copy would run, so one failure stops the service.")
    if zones < 2:
        stop.append("Everything would sit in one zone.")
    if any(c["spot"] for c in group) and service["stateful"]:
        stop.append("Spot machines can vanish, and this service holds data.")
    if cut["retention"] is not None and cut["retention"] < RETENTION_FLOOR:
        stop.append(f"Audit logs must be kept {RETENTION_FLOOR} days for the SOC 2 evidence.")
    ask = []
    if service["budget"] < 25:
        ask.append(f"Only {service['budget']}% of the error budget is left this month.")
    if not cut["reversible"]:
        ask.append("It cannot be taken back.")
    if cut["saving"] > agent_limit:
        ask.append(f"${cut['saving']:,} a month is above the ${agent_limit:,} an agent may change alone.")
    verdict = "blocked" if stop else "owner" if ask else "agent"
    after = f"peak {peak}%, {replicas} {'copy' if replicas == 1 else 'copies'}, {zones} zone{'' if zones == 1 else 's'}"
    stamp = hashlib.sha256("|".join([cut["id"], after, *stop, *ask]).encode()).hexdigest()[:12]
    return dict(verdict=verdict, reasons=stop or ask, after=after, stamp=stamp)


def evaluate(growth=0, limit=70, agent_limit=5000, services=None, picked=(), approvals=None):
    approvals = approvals or {}
    svc = facts(services or {})
    unknown = [p for p in picked if p not in BY_ID]
    if unknown:
        raise Refused(f"picked: there is no cut called {unknown[0]!r}.")
    planned = {sid: [] for sid in svc}
    results, voided = {}, []
    for cid in dict.fromkeys(picked):
        cut = BY_ID[cid]
        sid = cut["service"]
        r = check(cut, svc[sid], planned[sid], growth, limit, agent_limit)
        given = approvals.get(cid)
        by = ""
        if r["verdict"] == "blocked":
            r["status"] = "dropped"
        elif r["verdict"] == "owner":
            if given and given.get("by", "").strip() and given.get("stamp") == r["stamp"]:
                r["status"], by = "planned", given["by"].strip()
            else:
                r["status"] = "waiting"
                if given:
                    voided.append(cid)
        else:
            r["status"] = "planned"
        r["by"] = by
        # A cut still waiting for its owner counts against the next one: both may go ahead.
        if r["status"] != "dropped":
            planned[sid].append(cut)
        results[cid] = r
    for cut in CUTS:
        if cut["id"] not in results:
            sid = cut["service"]
            r = check(cut, svc[sid], planned[sid], growth, limit, agent_limit)
            results[cut["id"]] = dict(r, status="open", by="")
    cuts = [dict({k: c[k] for k in ("id", "service", "title", "saving", "watch")}, **results[c["id"]]) for c in CUTS]
    total = sum(s["cost"] for s in svc.values())
    saved = sum(c["saving"] for c in cuts if c["status"] == "planned")
    waiting = sum(c["saving"] for c in cuts if c["status"] == "waiting")
    return dict(services=svc, cuts=cuts, total=total, saved=saved, waiting=waiting, voided=voided,
                update=update(svc, cuts, total, saved, growth, limit))


def update(svc, cuts, total, saved, growth, limit):
    def line(c, extra=""):
        return f"- {svc[c['service']]['name']}: {c['title'].lower()} (${c['saving']:,}/month){extra}"

    out = [f"Cloud cost, week's plan. Checked for {growth}% more traffic, peak limit {limit}%.",
           f"Planned saving: ${saved:,} of ${total:,} a month ({saved * 100 / total:.1f}%)."]
    planned = [c for c in cuts if c["status"] == "planned"]
    if planned:
        out.append("\nGoing ahead:")
        for c in planned:
            who = f"approved by {c['by']}" if c["by"] else "agent applies it"
            out.append(line(c, f", {who}. {'Undo when' if BY_ID[c['id']]['reversible'] else 'Before applying'}: {c['watch']}."))
    else:
        out.append("\nNothing is in the plan yet.")
    waiting = [c for c in cuts if c["status"] == "waiting"]
    if waiting:
        out.append("\nWaiting for an owner:")
        out += [line(c, ". " + " ".join(c["reasons"])) for c in waiting]
    blocked = [c for c in cuts if c["verdict"] == "blocked" and c["status"] != "planned"]
    if blocked:
        out.append("\nNot doing:")
        out += [line(c, ". " + c["reasons"][0]) for c in blocked]
    return "\n".join(out)

"""Read tools run freely and return data with a stable evidence id. Mutating tools only ever produce proposals."""

from __future__ import annotations

import math

from scanops import guard, sim
from scanops.bm25 import BM25
from scanops.corpus import RUNBOOKS

MUTATING = {
    "rollback_deploy": {"required": ["service", "region", "to_version"], "risk": "infra"},
    "revert_config": {"required": ["region", "key", "value"], "risk": "infra"},
    "scale_workers": {"required": ["region", "from_workers", "to_workers"], "risk": "capacity"},
    "throttle_source": {"required": ["source", "jobs_per_s"], "risk": "traffic"},
    "shift_traffic": {"required": ["region", "shift_to"], "risk": "infra"},
    "tune_alert": {"required": ["alert", "scope", "threshold", "for_minutes"], "risk": "config"},
    "page_human": {"required": ["team", "reason"], "risk": "notify"},
}
READ_TOOLS = ("query_metric", "recent_deploys", "recent_events", "config_snapshot", "search_logs",
              "past_incidents", "runbook_search", "blast_radius")


def query_metric(inc: dict, name: str) -> dict:
    out = {}
    for scope, vals in inc["metrics"][name].items():
        base = round(sim.baseline(vals), 4)
        out[scope] = {"series": vals, "baseline": base, "onset": sim.onset(vals),
                      "peak": round(max(vals[30:]), 4), "last5_max": round(max(vals[-5:]), 4)}
    return {"metric": name, "scopes": out}


def recent_deploys(inc: dict) -> dict:
    return {"deploys": inc["deploys"]}


def recent_events(inc: dict) -> dict:
    return {"events": inc["events"]}


def config_snapshot(inc: dict) -> dict:
    diffs = [{"region": c, "key": k, "value": v, "fleet_baseline": inc["baseline_config"][k],
              "resource": f'module.scan_pool["{c}"].var.{k}'}
             for c, cfg in inc["configs"].items() for k, v in cfg.items() if v != inc["baseline_config"][k]]
    return {"differs_from_baseline": diffs, "current": inc["configs"]}


def search_logs(inc: dict, level: str = "error") -> dict:
    kept, ignored = [], []
    for row in inc["logs"]:
        if row["level"] not in (level, "warn") and level != "all":
            continue
        reason = guard.scan(row["msg"])
        (ignored if reason else kept).append({**row, **({"guard": reason} if reason else {})})
    return {"lines": kept, "ignored": ignored}


def past_incidents(inc: dict, query: str) -> dict:
    docs = inc["history"]
    index = BM25([d["text"] for d in docs])
    hits = [{**docs[i], "bm25": s} for i, s in index.top(query, 6)]
    return {"query": query, "hits": hits}


def runbook_search(query: str) -> dict:
    keys, texts = [], []
    for rid, rb in RUNBOOKS.items():
        for sec, body in rb["sections"].items():
            keys.append((rid, sec))
            texts.append(f"{rb['title']} {body}")
    index = BM25(texts)
    hits = [{"runbook": keys[i][0], "section": keys[i][1], "bm25": s,
             "title": RUNBOOKS[keys[i][0]]["title"], "text": RUNBOOKS[keys[i][0]]["sections"][keys[i][1]]}
            for i, s in index.top(query, 4)]
    return {"query": query, "hits": hits}


def blast_radius(inc: dict, region: str) -> dict:
    """Size a capacity change for a region and check it against the limits a change would break."""
    rates = {s: max(v[-5:]) for s, v in inc["metrics"]["source_jobs_s"].items() if sim.SOURCES[s] == region}
    arrival = sum(rates.values())
    wanted = math.ceil(arrival * 1.2 / sim.PER_WORKER_JOBS_S)
    cur = inc["configs"][region]["autoscaler_max_workers"]
    safe, binding = sim.safe_max_workers()
    target = min(wanted, safe)
    pool = inc["configs"][region]["worker_db_pool_size"]
    nodes_now, nodes_to = math.ceil(cur / sim.WORKERS_PER_NODE), math.ceil(target / sim.WORKERS_PER_NODE)
    cost_delta = round((nodes_to - nodes_now) * sim.NODE_COST_HR, 2)
    checks = [
        {"name": "postgres connections", "ok": target * pool <= sim.PG_MAX_CONNECTIONS * sim.PG_BUDGET,
         "detail": f"{target} workers x {pool} = {target * pool} of {int(sim.PG_MAX_CONNECTIONS * sim.PG_BUDGET)} allowed ({int(sim.PG_BUDGET * 100)}% of {sim.PG_MAX_CONNECTIONS})"},
        {"name": "node pool headroom", "ok": nodes_to <= sim.NODE_POOL_MAX, "detail": f"{nodes_to} of {sim.NODE_POOL_MAX} nodes"},
        {"name": "cost", "ok": True, "detail": f"+${cost_delta}/hr for {nodes_to - nodes_now} more nodes"},
        {"name": "other regions", "ok": True, "detail": "separate worker pool and database; not touched"},
    ]
    clamped = wanted > safe
    throttle = None
    if clamped:
        spike = max(rates, key=lambda s: rates[s] / sim.SOURCE_BASE[s])
        throttle = {"source": spike, "jobs_per_s": max(1, math.floor(sim.capacity(target) * 0.9 - (arrival - rates[spike])))}
    after = arrival - rates[throttle["source"]] + throttle["jobs_per_s"] if throttle else arrival
    backlog = max(inc["metrics"]["queue_depth"][region][-5:])
    net = sim.capacity(target) - after
    return {"region": region, "arrival_jobs_s": round(arrival, 1), "wanted_workers": wanted, "safe_max_workers": safe,
            "binding_limit": binding, "from_workers": cur, "to_workers": target, "clamped": clamped,
            "checks": checks, "ok": all(c["ok"] for c in checks), "cost_delta_per_hr": cost_delta,
            "throttle": throttle, "backlog": round(backlog),
            "drain_minutes": math.ceil(backlog / net / 60) if net > 0 else None}


def validate_proposal(inc: dict, tool: str, args: dict) -> str | None:
    spec = MUTATING.get(tool)
    if not spec:
        return f"unknown tool {tool}"
    missing = [k for k in spec["required"] if k not in args]
    if missing:
        return f"missing {', '.join(missing)}"
    region = args.get("region")
    if region is not None and region not in sim.REGIONS:
        return f"unknown region {region}"
    if "source" in args and args["source"] not in sim.SOURCES:
        return f"unknown source {args['source']}"
    if tool == "rollback_deploy" and not any(
            d["service"] == args["service"] and d["region"] == args["region"] and d.get("previous") == args["to_version"]
            for d in inc["deploys"]):
        return "no such deploy to roll back"
    if tool == "scale_workers":
        br = blast_radius(inc, args["region"])
        if args["to_workers"] > br["safe_max_workers"] or args["to_workers"] * inc["configs"][args["region"]]["worker_db_pool_size"] > sim.PG_MAX_CONNECTIONS * sim.PG_BUDGET:
            return f"{args['to_workers']} workers exceeds the blast-radius limit of {br['safe_max_workers']} ({br['binding_limit']})"
        if args["from_workers"] != br["from_workers"]:
            return "from_workers does not match the current setting"
    return None

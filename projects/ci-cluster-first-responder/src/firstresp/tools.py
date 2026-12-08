"""Read tools run freely and return data with a stable evidence id. Mutating tools only ever produce proposals."""

from __future__ import annotations

from firstresp import guard, sim
from firstresp.bm25 import BM25
from firstresp.corpus import RUNBOOKS

MUTATING = {
    "rollback_release": {"required": ["service", "cluster", "to_version"], "risk": "infra"},
    "revert_config": {"required": ["cluster", "key", "value"], "risk": "infra"},
    "shift_runners": {"required": ["cluster", "shift_to"], "risk": "infra"},
    "cap_namespace_jobs": {"required": ["namespace", "max_jobs_per_min"], "risk": "tenant"},
    "tune_alert": {"required": ["alert", "scope", "threshold", "for_minutes"], "risk": "config"},
    "open_merge_request": {"required": ["repo", "title", "files"], "risk": "config"},
    "page_human": {"required": ["team", "reason"], "risk": "notify"},
}
READ_TOOLS = ("query_metric", "recent_deploys", "recent_events", "config_snapshot", "search_logs",
              "past_incidents", "runbook_search")


def query_metric(inc: dict, name: str) -> dict:
    out = {}
    for scope, vals in inc["metrics"][name].items():
        base = round(sim.baseline(vals), 2)
        out[scope] = {"series": vals, "baseline": base, "onset": sim.onset(vals),
                      "peak": round(max(vals[30:]), 2), "last5_max": round(max(vals[-5:]), 2)}
    return {"metric": name, "scopes": out}


def recent_deploys(inc: dict) -> dict:
    return {"deploys": inc["deploys"]}


def recent_events(inc: dict) -> dict:
    return {"events": inc["events"]}


def config_snapshot(inc: dict) -> dict:
    diffs = [{"cluster": c, "key": k, "value": v, "fleet_baseline": inc["baseline_config"][k]}
             for c, cfg in inc["configs"].items() for k, v in cfg.items() if v != inc["baseline_config"][k]]
    return {"differs_from_baseline": diffs}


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


def validate_proposal(inc: dict, tool: str, args: dict) -> str | None:
    spec = MUTATING.get(tool)
    if not spec:
        return f"unknown tool {tool}"
    missing = [k for k in spec["required"] if k not in args]
    if missing:
        return f"missing {', '.join(missing)}"
    cluster = args.get("cluster")
    if cluster is not None and cluster not in sim.CLUSTERS:
        return f"unknown cluster {cluster}"
    if "namespace" in args and args["namespace"] not in sim.NAMESPACES:
        return f"unknown namespace {args['namespace']}"
    if tool == "rollback_release" and not any(
            d["service"] == args["service"] and d["cluster"] == args["cluster"] and d.get("previous") == args["to_version"]
            for d in inc["deploys"]):
        return "no such deploy to roll back"
    return None

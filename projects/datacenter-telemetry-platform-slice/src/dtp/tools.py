"""Tool interface an assistant can call. Same Scope, same tenant, same latency path as the REST API."""

from __future__ import annotations

import re

from . import llm
from .repo import Scope, window

TOOLS = [
    {
        "name": "list_assets",
        "description": "List assets of one type (site, hall or rack) the caller's tenant owns.",
        "input_schema": {
            "type": "object",
            "properties": {"type": {"type": "string", "enum": ["site", "hall", "rack"]}},
            "required": ["type"],
        },
    },
    {
        "name": "latest_reading",
        "description": "Most recent value of a metric on one asset.",
        "input_schema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string"},
                "metric": {"type": "string", "enum": ["temp_c", "power_kw", "humidity_pct"]},
            },
            "required": ["asset_id", "metric"],
        },
    },
    {
        "name": "hottest_assets",
        "description": "Racks ranked by the maximum of a metric over the last N hours of history.",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric": {"type": "string", "enum": ["temp_c", "power_kw", "humidity_pct"]},
                "hours": {"type": "integer", "minimum": 1, "maximum": 72},
                "limit": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            "required": ["metric", "hours"],
        },
    },
    {
        "name": "hall_power",
        "description": "Average power draw per hall over the last N hours.",
        "input_schema": {
            "type": "object",
            "properties": {"hours": {"type": "integer", "minimum": 1, "maximum": 72}},
            "required": ["hours"],
        },
    },
    {
        "name": "recent_events",
        "description": "Operational events (alarms, warnings) recorded for the tenant.",
        "input_schema": {"type": "object", "properties": {}},
    },
]

METRIC_WORDS = [("temp", "temp_c"), ("hot", "temp_c"), ("power", "power_kw"), ("kw", "power_kw"), ("humid", "humidity_pct")]


class ToolError(Exception):
    pass


def call(scope: Scope, name: str, args: dict) -> dict:
    start, end = window()
    if name == "list_assets":
        t = args.get("type")
        if t not in ("site", "hall", "rack"):
            raise ToolError("type must be site, hall or rack")
        return {"assets": [{"id": r[0], "name": r[3]} for r in scope.assets() if r[2] == t]}
    if name == "latest_reading":
        asset, metric = args.get("asset_id", ""), args.get("metric", "")
        if not scope.asset(asset):
            raise ToolError(f"asset {asset!r} not found")
        pt = next((p for p in scope.points(asset) if p[2] == metric), None)
        if not pt:
            raise ToolError(f"asset {asset!r} has no metric {metric!r}")
        ts, v = scope.latest(pt[0])
        return {"asset_id": asset, "metric": metric, "value": v, "unit": pt[3], "ts": ts}
    if name == "hottest_assets":
        metric, hours, limit = args.get("metric"), int(args.get("hours", 24)), int(args.get("limit", 3))
        if metric not in ("temp_c", "power_kw", "humidity_pct") or not 1 <= hours <= 72:
            raise ToolError("metric or hours out of range")
        racks = [r for r in scope.assets() if r[2] == "rack"]
        ranked, ms, plan = [], 0.0, "rollup"
        for r in racks:
            pt = next(p for p in scope.points(r[0]) if p[2] == metric)
            res = scope.series(pt[0], end - hours * 3600, end)
            ms += res["ms"]
            plan = res["plan"]
            if res["rows"]:
                peak = max(x["max"] if "max" in x else x["value"] for x in res["rows"])
                ranked.append({"asset_id": r[0], "name": r[3], "max": round(peak, 2), "unit": pt[3]})
        ranked.sort(key=lambda x: -x["max"])
        return {"metric": metric, "hours": hours, "plan": plan, "query_ms": round(ms, 2), "top": ranked[:limit]}
    if name == "hall_power":
        hours = int(args.get("hours", 24))
        if not 1 <= hours <= 72:
            raise ToolError("hours out of range")
        rows = scope.hall_power(end - hours * 3600, end)
        names = {r[0]: r[3] for r in scope.assets()}
        return {
            "hours": hours,
            "halls": sorted(
                ({"asset_id": a, "name": f"{names.get(a, a)}", "avg_kw_per_rack_sensor": round(v, 2)} for a, v in rows),
                key=lambda x: x["asset_id"],
            ),
        }
    if name == "recent_events":
        return {"events": [{"id": i, "ts": ts, "asset_id": a, "severity": s, "text": t} for i, ts, a, s, t in scope.events()]}
    raise ToolError(f"unknown tool {name!r}")


def route(question: str) -> tuple[str, dict] | None:
    q = question.lower()
    hours = 24
    m = re.search(r"(\d+)\s*(hour|hr|h\b)", q)
    if m:
        hours = min(72, max(1, int(m.group(1))))
    elif "week" in q or "3 day" in q or "three day" in q:
        hours = 72
    metric = next((m for w, m in METRIC_WORDS if w in q), None)
    asset = re.search(r"site-\d+(?:-h\d)?(?:-r\d)?", q)
    if re.search(r"event|alarm|warning|incident", q):
        return "recent_events", {}
    if "hall" in q and ("power" in q or "kw" in q):
        return "hall_power", {"hours": hours}
    if asset and metric and re.search(r"now|latest|current|reading", q):
        return "latest_reading", {"asset_id": asset.group(0), "metric": metric}
    if re.search(r"hottest|highest|peak|most|ran hot", q):
        return "hottest_assets", {"metric": metric or "temp_c", "hours": hours, "limit": 3}
    if re.search(r"list|which|what", q) and re.search(r"rack|hall|site", q):
        return "list_assets", {"type": next(t for t in ("rack", "hall", "site") if t in q)}
    return None


def facts_text(name: str, out: dict) -> str:
    if name == "hottest_assets":
        top = "; ".join(f"{x['name']} ({x['asset_id']}) peaked at {x['max']} {x['unit']}" for x in out["top"])
        return f"Over the last {out['hours']} hours the highest {out['metric']} values were: {top}."
    if name == "hall_power":
        body = "; ".join(f"{x['asset_id']} averaged {x['avg_kw_per_rack_sensor']} kW" for x in out["halls"])
        return f"Average power per rack sensor over the last {out['hours']} hours: {body}."
    if name == "recent_events":
        return " ".join(f"[{e['severity']}] {e['asset_id']}: {e['text']}." for e in out["events"]) or "No events recorded."
    if name == "latest_reading":
        return f"{out['asset_id']} {out['metric']} is {out['value']} {out['unit']}."
    return f"{len(out['assets'])} {name.replace('list_', '')} found: " + ", ".join(a["id"] for a in out["assets"][:12]) + "."


def numbers_ok(text: str, facts: str) -> bool:
    return all(n in facts for n in re.findall(r"\d+(?:\.\d+)?", text))


def ask(scope: Scope, question: str, use_model: bool = False, visitor: str = "") -> dict:
    routed = route(question)
    if not routed:
        return {
            "routed": None,
            "answer": "No tool matches that question. Tools available: " + ", ".join(t["name"] for t in TOOLS) + ".",
            "source": "tool router",
        }
    name, args = routed
    try:
        out = call(scope, name, args)
    except ToolError as e:
        return {
            "routed": {"tool": name, "args": args},
            "error": str(e),
            "answer": f"The tool refused: {e}.",
            "source": "tool router",
        }
    facts = facts_text(name, out)
    answer, source = facts, "templated from tool output (no model)"
    if use_model and llm.enabled():
        try:
            rep = llm.chat(
                "Rephrase the facts in two plain sentences for a data-centre operator. Use only the numbers given.",
                facts,
                visitor,
                120,
            )
        except llm.LimitReached:
            rep = None
        if rep and numbers_ok(rep.text, facts) and not any(w in rep.text.lower() for w in ("tenant",)):
            answer, source = rep.text, llm.source_label(rep)
        else:
            source = llm.source_label(rep, rejected=rep is not None)
    return {"routed": {"tool": name, "args": args}, "result": out, "answer": answer, "source": source}

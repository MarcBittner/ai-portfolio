"""Question + token -> answer. One code path for the widget, the API, the CLI and the eval."""

from __future__ import annotations

import math
import sqlite3

from embedded_analytics import ai, llm, planner
from embedded_analytics.data import TENANTS, build
from embedded_analytics.spec import (
    METRICS,
    Spec,
    chart_kind,
    compile_sql,
    describe,
    render,
)

_DB: sqlite3.Connection | None = None


def db() -> sqlite3.Connection:
    global _DB
    if _DB is None:
        _DB = build()
    return _DB


def execute(spec: Spec, tenant_id: str) -> tuple[list[dict], str]:
    sql, params = compile_sql(spec, tenant_id)
    cur = db().execute(sql, params)
    rows = []
    for rec in cur.fetchall():
        rows.append({"group": rec[0], "value": rec[1]} if spec.group_by else {"value": rec[0]})
    return rows, render(sql, params)


def _fmt(metric: str, v: float) -> str:
    if metric == "count":
        return f"{int(v):,}"
    if metric == "failure_rate":
        return f"{v:g}%"
    return f"${v:,.2f}"


def code_summary(spec: Spec, rows: list[dict]) -> str:
    name = METRICS[spec.metric][0].split(" (")[0].lower()
    if not rows:
        return "No transfers match."
    if not spec.group_by:
        return f"{_fmt(spec.metric, rows[0]['value'])} {name}."
    best = max(rows, key=lambda r: r["value"])
    total = math.fsum(r["value"] for r in rows)
    if spec.metric in ("count", "volume", "fees") and total:
        return (f"{best['group']} is highest at {_fmt(spec.metric, best['value'])}, "
                f"{best['value'] / total:.0%} of the {len(rows)} shown.")
    return f"{best['group']} is highest at {_fmt(spec.metric, best['value'])}."


def answer(question: str, tenant_id: str, mode: str = "rules", visitor: str = "") -> dict:
    if tenant_id not in TENANTS:
        raise KeyError(tenant_id)
    out: dict = {"question": question, "tenant": TENANTS[tenant_id]["name"], "mode": mode,
                 "status": "ok", "planner": {"used": "rules", "tier": None, "label": "",
                                             "note": None}}
    p = planner.plan(question)
    if p.kind == "refused" or p.hard:
        out.update(status=p.kind, message=p.reason)
        return out
    spec, rules_spec = p.spec, p.spec
    if mode == "ai" and llm.configured():
        mspec, info = ai.model_plan(question, visitor)
        out["planner"].update(tier=info["tier"], label=info["label"], note=info["error"])
        if mspec is not None:
            spec = mspec
            out["planner"]["used"] = "model"
            agrees = rules_spec is not None and mspec.to_dict() == rules_spec.to_dict()
            out["planner"]["agrees_with_rules"] = agrees
            if rules_spec is not None and not agrees:
                out["planner"]["note"] = "the rules planner would have run: " + describe(rules_spec)
        elif spec is not None:
            out["planner"]["note"] = (info["error"] or "") + "; the rules planner answered"
    elif mode == "ai":
        out["planner"]["note"] = "no model configured; the rules planner answered"
    if spec is None:
        out.update(status="unsupported", message=p.reason)
        return out
    rows, sql = execute(spec, tenant_id)
    out.update(spec=spec.to_dict(), sql=sql, rows=rows, chart=chart_kind(spec),
               title=describe(spec), metric_label=METRICS[spec.metric][0],
               summary=code_summary(spec, rows), summary_by="code")
    if mode == "ai" and llm.configured() and rows:
        text, info = ai.model_summary(spec, rows, visitor)
        out["summary_model"] = {"tier": info["tier"], "label": info["label"],
                                "note": info["error"]}
        if text:
            out["summary"], out["summary_by"] = text, "model"
    return out


def _cell(v: object) -> str:
    t = str(v)
    if t[:1] in ("=", "+", "-", "@"):
        t = "'" + t
    return '"' + t.replace('"', '""') + '"'


def to_csv(result: dict) -> str:
    grouped = bool(result["spec"]["group_by"])
    head = [result["spec"]["group_by"], result["metric_label"]] if grouped else [result["metric_label"]]
    lines = [",".join(_cell(h) for h in head)]
    for r in result["rows"]:
        lines.append(",".join(_cell(c) for c in ([r["group"], r["value"]] if grouped else [r["value"]])))
    return "\n".join(lines) + "\n"

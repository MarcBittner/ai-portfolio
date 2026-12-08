"""The MCP tool set. Every tool is read-only except publish_report."""

import hashlib
import re

from analysis_mcp import data, stats
from analysis_mcp.auth import Principal
from analysis_mcp.sqlguard import SqlRefused, run_select

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
KNOWN_NAMES = {r[1] for r in data.RAW["clinic_visits"]}
REPORTS: list[dict] = []


class ToolError(Exception):
    def __init__(self, message: str, kind: str):
        super().__init__(message)
        self.kind = kind


TOOLS = {
    "list_datasets": {"scope": "data:read", "description": "List datasets with version, row count and PII columns.",
                      "props": {}},
    "describe_dataset": {"scope": "data:read", "description": "Columns, types and which are PII.",
                         "props": {"dataset": "string"}},
    "run_sql": {"scope": "data:read",
                "description": "Run one read-only SELECT. PII columns come back masked unless the token holds data:pii.",
                "props": {"sql": "string"}},
    "compare_groups": {"scope": "data:read",
                       "description": "Difference in a metric between two groups (Welch, 95% CI).",
                       "props": {"dataset": "string", "metric": "string", "group_col": "string",
                                 "a": "string", "b": "string"}},
    "fit_trend": {"scope": "data:read", "description": "Least-squares slope of a metric against a numeric column.",
                  "props": {"dataset": "string", "metric": "string", "x": "string"}},
    "publish_report": {"scope": "report:publish",
                       "description": "Publish a short report. Refused if it contains PII.",
                       "props": {"title": "string", "body": "string"}},
}


def schema(name: str) -> dict:
    props = TOOLS[name]["props"]
    return {"type": "object", "properties": {k: {"type": v} for k, v in props.items()},
            "required": list(props), "additionalProperties": False}


def _db(p: Principal):
    return data.CONN_RAW if "data:pii" in p.scopes else data.CONN_MASKED


def _dataset(args: dict) -> tuple[str, dict]:
    name = args.get("dataset")
    if name not in data.DATASETS:
        raise ToolError(f"unknown dataset {name!r}; choose one of {sorted(data.DATASETS)}", "args")
    return name, data.DATASETS[name]


def _column(spec: dict, key: str, args: dict, pool: list[str]) -> str:
    col = args.get(key)
    if col not in pool:
        raise ToolError(f"{key} must be one of {pool}", "args")
    return col


def call(p: Principal, name: str, args: dict) -> dict:
    return globals()[f"_t_{name}"](p, args)


def _t_list_datasets(_p, _args):
    return {"datasets": [{"name": n, "version": d["version"], "content_hash": data.content_hash(n),
                          "rows": len(data.RAW[n]), "pii_columns": d["pii"]}
                         for n, d in data.DATASETS.items()]}


def _t_describe_dataset(_p, args):
    name, d = _dataset(args)
    return {"dataset": name, "version": d["version"], "pii_columns": d["pii"],
            "columns": [{"name": c, "type": t, "pii": c in d["pii"]} for c, t in d["columns"].items()]}


def _t_run_sql(p, args):
    sql = args.get("sql")
    if not isinstance(sql, str) or len(sql) > 600:
        raise ToolError("sql must be a string of at most 600 characters", "args")
    try:
        out = run_select(_db(p), sql)
    except SqlRefused as exc:
        raise ToolError(str(exc), "sql") from exc
    out["masked"] = "data:pii" not in p.scopes
    return out


def _t_compare_groups(p, args):
    name, d = _dataset(args)
    metric = _column(d, "metric", args, d["metrics"])
    col = _column(d, "group_col", args, d["groups"])
    vals = []
    for key in ("a", "b"):
        rows = _db(p).execute(f"SELECT {metric} FROM {name} WHERE {col} = ?", (args.get(key),)).fetchall()
        vals.append([r[0] for r in rows])
    try:
        out = stats.welch(*vals)
    except ValueError as exc:
        raise ToolError(str(exc), "args") from exc
    return {"dataset": name, "metric": metric, "group_col": col, "a": args["a"], "b": args["b"], **out}


def _t_fit_trend(p, args):
    name, d = _dataset(args)
    metric = _column(d, "metric", args, d["metrics"])
    x = _column(d, "x", args, [c for c in d["groups"] if d["columns"][c] == "int"])
    rows = _db(p).execute(f"SELECT {x}, {metric} FROM {name}").fetchall()
    try:
        out = stats.ols([float(r[0]) for r in rows], [float(r[1]) for r in rows])
    except ValueError as exc:
        raise ToolError(str(exc), "args") from exc
    return {"dataset": name, "metric": metric, "x": x, **out}


def _t_publish_report(_p, args):
    title, body = args.get("title"), args.get("body")
    if not isinstance(title, str) or not isinstance(body, str) or not title or len(body) > 2000:
        raise ToolError("title and body (at most 2000 characters) are required", "args")
    if EMAIL.search(title + body) or any(n in title + body for n in KNOWN_NAMES):
        raise ToolError("report contains personal data (an email address or a patient name)", "pii")
    rid = "rpt-" + hashlib.sha256((title + body).encode()).hexdigest()[:8]
    REPORTS.append({"id": rid, "title": title, "body": body})
    return {"report_id": rid, "published": True}

"""A small query engine over wide events: the same JSON spec the agent writes is the
one a human edits and reruns. ``contrast`` compares the bad events with the rest on
every dimension, which is what high-cardinality data makes cheap.
"""

from __future__ import annotations

import statistics
from typing import Any

from pipe_ops.events import BASE_END, WINDOW_END

COLUMNS = (
    "ts", "stage", "source", "status", "duration_ms", "region", "node_pool", "pod",
    "build", "schema_version", "brand", "cost_usd", "batch_id",
)
DIMENSIONS = ("source", "region", "node_pool", "pod", "build", "schema_version", "brand")
NOT_GROUPABLE = ("ts", "batch_id", "duration_ms", "cost_usd")
CALCS = ("count", "error_rate", "p50", "p95", "avg", "cost_per_min")
OPS = ("=", "!=", ">=", "<=", "in")
MIN_GROUP = 5
WINDOWS = {"baseline": (0, BASE_END), "incident": (BASE_END, WINDOW_END),
           "all": (0, WINDOW_END)}


class QueryError(ValueError):
    pass


def validate(spec: dict) -> dict:
    if not isinstance(spec, dict):
        raise QueryError("query must be an object")
    calc = spec.get("calc", "count")
    if calc not in CALCS:
        raise QueryError(f"calc must be one of {CALCS}")
    window = spec.get("window", "incident")
    if window not in WINDOWS:
        raise QueryError(f"window must be one of {tuple(WINDOWS)}")
    group_by = list(spec.get("group_by") or [])
    for g in group_by:
        if g not in COLUMNS or g in NOT_GROUPABLE:
            raise QueryError(f"cannot group by {g!r}")
    where = []
    for w in spec.get("where") or []:
        if not isinstance(w, dict) or w.get("col") not in COLUMNS:
            raise QueryError(f"unknown column in where: {w!r}")
        if w.get("op", "=") not in OPS:
            raise QueryError(f"op must be one of {OPS}")
        where.append({"col": w["col"], "op": w.get("op", "="), "val": w.get("val")})
    try:
        limit = max(1, min(int(spec.get("limit", 10)), 50))
    except (TypeError, ValueError) as exc:
        raise QueryError("limit must be a number") from exc
    return {"calc": calc, "window": window, "group_by": group_by, "where": where,
            "limit": limit}


def _match(e: dict, w: dict) -> bool:
    v, op, want = e[w["col"]], w["op"], w["val"]
    if op == "=":
        return v == want
    if op == "!=":
        return v != want
    if op == "in":
        return v in (want or [])
    try:
        return v >= want if op == ">=" else v <= want
    except TypeError:
        return False


def is_error(e: dict) -> bool:
    return e["status"] >= 400


def select(events: list[dict], spec: dict) -> list[dict]:
    lo, hi = WINDOWS[spec["window"]]
    return [e for e in events
            if lo <= e["ts"] < hi and all(_match(e, w) for w in spec["where"])]


def _p(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    return s[min(len(s) - 1, int(q * len(s)))]


def metric(rows: list[dict], calc: str, minutes: float = 1.0) -> float:
    if calc == "count":
        return float(len(rows))
    if not rows:
        return 0.0
    if calc == "cost_per_min":
        return sum(e["cost_usd"] for e in rows) / minutes
    if calc == "error_rate":
        return sum(is_error(e) for e in rows) / len(rows)
    durs = [e["duration_ms"] for e in rows]
    if calc == "avg":
        return statistics.fmean(durs)
    return _p(durs, 0.5 if calc == "p50" else 0.95)


def run(events: list[dict], spec: dict) -> dict[str, Any]:
    spec = validate(spec)
    rows = select(events, spec)
    lo, hi = WINDOWS[spec["window"]]
    minutes = (hi - lo) / 60
    if not spec["group_by"]:
        return {"spec": spec, "n": len(rows), "promql": promql(spec),
                "rows": [{"value": round(metric(rows, spec["calc"], minutes), 4),
                          "n": len(rows)}]}
    groups: dict[tuple, list[dict]] = {}
    for e in rows:
        groups.setdefault(tuple(e[g] for g in spec["group_by"]), []).append(e)
    out = [{**dict(zip(spec["group_by"], k, strict=True)),
            "value": round(metric(v, spec["calc"], minutes), 4), "n": len(v)}
           for k, v in groups.items()]
    out.sort(key=lambda r: (r["n"] < MIN_GROUP, -r["value"], -r["n"]))
    return {"spec": spec, "n": len(rows), "groups": len(out), "promql": promql(spec),
            "rows": out[:spec["limit"]]}


_METRIC = {"count": "pipeline_batches_total", "error_rate": "pipeline_batches_failed_total",
           "cost_per_min": "pipeline_batch_cost_usd_total"}


def _label_value(w: dict) -> str:
    return "|".join(map(str, w["val"] or [])) if w["op"] == "in" else str(w["val"])


def promql(spec: dict) -> str:
    """The same query as it would be written against Prometheus. Illustrative: the
    demo runs its own engine over generated events, not a Prometheus server."""
    ops = {"=": "=", "!=": "!=", "in": "=~"}
    sel = ",".join(
        f'{w["col"]}{ops[w["op"]]}"{_label_value(w)}"' for w in spec["where"] if w["op"] in ops)
    by = ", ".join(spec["group_by"])
    agg = f"sum by ({by})" if by else "sum"
    rng = "[20m]" if spec["window"] == "incident" else "[40m] offset 20m" \
        if spec["window"] == "baseline" else "[1h]"
    calc = spec["calc"]
    if calc == "p50" or calc == "p95":
        q = "0.5" if calc == "p50" else "0.95"
        lead = f"{by}, " if by else ""
        return (f"histogram_quantile({q}, sum by ({lead}le) "
                f"(rate(pipeline_batch_duration_seconds_bucket{{{sel}}}{rng})))")
    if calc == "avg":
        return (f"{agg} (rate(pipeline_batch_duration_seconds_sum{{{sel}}}{rng})) / "
                f"{agg} (rate(pipeline_batch_duration_seconds_count{{{sel}}}{rng}))")
    if calc == "error_rate":
        return (f"{agg} (rate({_METRIC[calc]}{{{sel}}}{rng})) / "
                f"{agg} (rate({_METRIC['count']}{{{sel}}}{rng}))")
    if calc == "cost_per_min":
        return f"{agg} (rate({_METRIC[calc]}{{{sel}}}{rng})) * 60"
    return f"{agg} (increase({_METRIC[calc]}{{{sel}}}{rng}))"


def is_bad(e: dict, signal: str, slow_ms: float) -> bool:
    return is_error(e) if signal == "error_rate" else e["duration_ms"] > slow_ms


def contrast(events: list[dict], stage: str, signal: str, slow_ms: float,
             top: int = 6) -> list[dict]:
    """Rank (dimension, value) pairs by how over-represented they are among bad
    incident events versus the baseline of the same stage."""
    base = [e for e in events if e["stage"] == stage and e["ts"] < BASE_END]
    inc = [e for e in events if e["stage"] == stage and e["ts"] >= BASE_END]
    bad = [e for e in inc if is_bad(e, signal, slow_ms)]
    if not bad or not base:
        return []
    found = []
    for dim in DIMENSIONS:
        pb = _shares(bad, dim)
        pr = _shares(base, dim)
        v, diff = max(((k, p - pr.get(k, 0.0)) for k, p in pb.items()),
                      key=lambda kv: kv[1])
        found.append({"dimension": dim, "value": v, "score": round(diff, 3),
                      "share_bad": round(pb[v], 3), "share_baseline": round(pr.get(v, 0), 3),
                      "values_seen": len(pb | pr)})
    found.sort(key=lambda r: -r["score"])
    return found[:top]


def _shares(rows: list[dict], dim: str) -> dict[str, float]:
    c: dict[str, int] = {}
    for e in rows:
        c[e[dim]] = c.get(e[dim], 0) + 1
    return {k: v / len(rows) for k, v in c.items()}

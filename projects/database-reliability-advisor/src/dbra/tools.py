"""Read tools over one scenario's telemetry. The agent calls them and so can a human:
every notebook cell holds the exact JSON spec it ran, editable and rerunnable."""

from __future__ import annotations

import statistics

from dbra import planner
from dbra.fleet import BASE_END, HOSTS, QUERIES, TERRAFORM, WINDOWS, Fleet

METRICS = ("p95_ms", "cpu_pct", "conns", "conns_pct", "repl_lag_s", "write_mb_s", "hit_rate",
           "evictions", "mem_pct")
TOOLS = ("metric", "slow_queries", "conn_by_app", "events", "params_diff", "explain")


class ToolError(ValueError):
    pass


def _window(spec: dict) -> tuple[int, int]:
    w = spec.get("window", "incident")
    if w not in WINDOWS:
        raise ToolError(f"window must be one of {tuple(WINDOWS)}")
    return WINDOWS[w]


def _host(spec: dict, required: bool = True) -> str | None:
    h = spec.get("host")
    if h is None and not required:
        return None
    if h not in HOSTS:
        raise ToolError(f"host must be one of {tuple(HOSTS)}")
    return h


def series(fl: Fleet, host: str, name: str) -> list[float]:
    if name == "conns_pct":
        cap = float(fl.params[host].get("max_connections", 0)) or 1.0
        return [100 * v / cap for v in fl.series[(host, "conns")]]
    if (host, name) not in fl.series:
        raise ToolError(f"{host} has no metric {name!r}")
    return fl.series[(host, name)]


def summarize(vals: list[float]) -> dict:
    return {"mean": round(statistics.fmean(vals), 3), "max": round(max(vals), 3),
            "last": round(vals[-1], 3)}


def run(fl: Fleet, spec: dict) -> dict:
    if not isinstance(spec, dict) or spec.get("tool") not in TOOLS:
        raise ToolError(f"spec must be an object with tool in {TOOLS}")
    return _TOOL[spec["tool"]](fl, spec)


def _metric(fl: Fleet, spec: dict) -> dict:
    host, name = _host(spec), spec.get("name")
    if name not in METRICS:
        raise ToolError(f"name must be one of {METRICS}")
    s = series(fl, host, name)
    rows = [{"window": w, **summarize(s[lo:hi])} for w, (lo, hi) in WINDOWS.items()
            if w != "all"]
    return {"spec": spec, "n": len(s), "rows": rows}


def _slow(fl: Fleet, spec: dict) -> dict:
    lo, hi = _window(spec)
    host = _host(spec, required=False)
    group = spec.get("group_by", "fingerprint")
    if group not in ("fingerprint", "app", "host"):
        raise ToolError("group_by must be fingerprint, app or host")
    rows = [r for r in fl.slow if lo <= r["ts"] < hi and (host is None or r["host"] == host)]
    total = sum(r["duration_ms"] for r in rows) or 1.0
    acc: dict[str, list[float]] = {}
    for r in rows:
        acc.setdefault(r[group], []).append(r["duration_ms"])
    out = [{group: k, "n": len(v), "mean_ms": round(statistics.fmean(v), 1),
            "share": round(sum(v) / total, 3)} for k, v in acc.items()]
    out.sort(key=lambda r: -r["share"])
    return {"spec": spec, "n": len(rows), "rows": out[:10]}


def _conns(fl: Fleet, spec: dict) -> dict:
    host = _host(spec)
    apps = fl.conn_by_app.get(host)
    if apps is None:
        raise ToolError(f"no per-application connection data for {host}")
    from dbra.fleet import APPS
    rows = []
    for app, s in zip(APPS, apps, strict=True):
        b, i = statistics.fmean(s[:BASE_END]), statistics.fmean(s[BASE_END:])
        rows.append({"app": app, "baseline": round(b, 1), "incident": round(i, 1),
                     "ratio": round(i / max(b, 1.0), 2)})
    tot = sum(r["incident"] for r in rows) or 1.0
    for r in rows:
        r["share"] = round(r["incident"] / tot, 3)
    rows.sort(key=lambda r: -r["incident"])
    return {"spec": spec, "n": len(rows), "rows": rows}


def _events(fl: Fleet, spec: dict) -> dict:
    lo, hi = _window(spec)
    lead = 5 if spec.get("window", "incident") == "incident" else 0
    rows = [e for e in fl.events if lo - lead <= e["ts"] < hi]
    return {"spec": spec, "n": len(rows), "rows": rows}


def _params(fl: Fleet, spec: dict) -> dict:
    host = _host(spec, required=False)
    rows = []
    for h, p in fl.params.items():
        if host and h != host:
            continue
        want = TERRAFORM[HOSTS[h]["engine"]]
        rows += [{"host": h, "param": k, "actual": p[k], "terraform": want[k]}
                 for k in want if p.get(k) != want[k]]
    return {"spec": spec, "n": len(rows), "rows": rows}


def _explain(fl: Fleet, spec: dict) -> dict:
    fp = spec.get("fingerprint")
    if fp not in QUERIES:
        raise ToolError(f"fingerprint must be one of {tuple(QUERIES)}")
    r = planner.recommend(fp)
    return {"spec": spec, "n": 1, "rows": [{
        "fingerprint": fp, "plan_now": r["before"]["node"], "index_now": r["before"]["index"],
        "cost_now": r["before"]["cost"], "best_new_index": ", ".join(r["columns"]),
        "cost_with_it": r["after"]["cost"], "gain": r["gain"],
        "already_covered_by": r["already_covered_by"]}]}


_TOOL = {"metric": _metric, "slow_queries": _slow, "conn_by_app": _conns,
         "events": _events, "params_diff": _params, "explain": _explain}

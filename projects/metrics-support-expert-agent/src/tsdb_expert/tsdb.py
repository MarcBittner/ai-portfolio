"""Read-only analysis of a simulated database: the selector parser and cost explainer
for a customer's query, and the cardinality, churn, duplicate and limit measurements
the agent cites as evidence."""

from __future__ import annotations

import re
from collections import Counter

from tsdb_expert.sim import Case, Series

UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
SAMPLES_PER_SEC = 25_000_000
_MATCHER = re.compile(r'([a-zA-Z_][\w]*)\s*(=~|!~|!=|=)\s*"((?:[^"\\]|\\.)*)"')
_RANGE = re.compile(r"\[(\d+)([smhdw])\]")
_TOKEN = re.compile(r"[a-zA-Z_:][\w:]*(?!\w|\s*\()")
_GROUPING = re.compile(r"\b(?:by|without)\s*\([^)]*\)")
_FUNCS = {"rate", "irate", "sum", "avg", "min", "max", "count", "by", "without", "increase",
          "histogram_quantile", "topk", "bottomk", "delta", "deriv", "sum_over_time",
          "avg_over_time", "max_over_time", "quantile_over_time", "abs", "clamp_min", "on",
          "ignoring", "group_left", "group_right", "offset", "and", "or", "unless"}
UNSAFE_REGEX = re.compile(r"[)\]]\s*[+*{]|\\[1-9]")


class QueryError(ValueError):
    pass


def duration(text: str) -> int:
    m = re.fullmatch(r"(\d+)([smhdw])", text.strip())
    if not m:
        raise QueryError(f"cannot read duration {text!r}")
    return int(m.group(1)) * UNITS[m.group(2)]


def parse(query: str) -> dict:
    if len(query) > 300:
        raise QueryError("query is longer than 300 characters")
    block = re.search(r"\{([^{}]*)\}", query)
    matchers = []
    if block:
        for name, op, val in _MATCHER.findall(block.group(1)):
            if op in ("=~", "!~") and (len(val) > 80 or UNSAFE_REGEX.search(val)):
                raise QueryError("regex too complex for the simulator (nested repetition)")
            matchers.append((name, op, val))
    bare = _RANGE.sub("", _GROUPING.sub("", re.sub(r"\{[^{}]*\}", "", query)))
    names = [n for n in _TOKEN.findall(bare) if n not in _FUNCS]
    if names and not any(m[0] == "__name__" for m in matchers):
        matchers.insert(0, ("__name__", "=", names[0]))
    if not matchers:
        raise QueryError("no metric selector found")
    rng = _RANGE.search(query)
    return {"matchers": matchers, "window": int(rng.group(1)) * UNITS[rng.group(2)] if rng
            else None}


def _match(s: Series, matchers) -> bool:
    for name, op, val in matchers:
        have = s.metric if name == "__name__" else (s.label(name) or "")
        if op == "=" and have != val or op == "!=" and have == val:
            return False
        if op in ("=~", "!~"):
            hit = re.fullmatch(val, have) is not None
            if hit != (op == "=~"):
                return False
    return True


def alive(s: Series) -> bool:
    return s.died is None


def active_1h(s: Series) -> bool:
    return s.died is None or s.died < 60


def seen_24h(s: Series) -> bool:
    return s.died is None or s.died < 1440


def promql_label(spec: dict) -> str:
    return ", ".join(f'{n}{o}"{v}"' for n, o, v in spec["matchers"])


def explain(case: Case, query: str, range_text: str | None = None,
            step_text: str | None = None) -> dict:
    spec = parse(query)
    range_s = duration(range_text or case.ticket["range"])
    step_s = duration(step_text or case.ticket["step"])
    matched = [s for s in case.series if active_1h(s) and _match(s, spec["matchers"])]
    window = spec["window"] or 300
    leading_wild = any(o == "=~" and v.startswith((".*", ".+")) or n == "__name__" and o == "=~"
                       for n, o, v in spec["matchers"])
    index = len([s for s in case.series if active_1h(s)]) if leading_wild else len(matched)
    samples = sum((range_s + window) // s.interval for s in matched)
    intervals = sorted({s.interval for s in matched})
    per_window = window / intervals[0] if intervals else 0
    return {
        "selector": "{" + promql_label(spec) + "}", "range_s": range_s, "step_s": step_s,
        "window_s": window, "matched_series": len(matched), "index_entries_scanned": index,
        "leading_wildcard": leading_wild, "samples_scanned": samples,
        "est_seconds": round(samples / SAMPLES_PER_SEC, 2), "scrape_intervals": intervals,
        "samples_per_window": round(per_window, 2),
        "rate_has_data": per_window >= 2 if intervals else None,
        "points_returned": range_s // step_s,
    }


def inventory(case: Case) -> dict:
    live = [s for s in case.series if active_1h(s)]
    by = Counter(s.metric for s in case.series if seen_24h(s))
    return {"active_1h": len(live), "seen_24h": sum(by.values()),
            "top_metrics": [{"metric": m, "series": n,
                             "share": round(n / sum(by.values()), 3)}
                            for m, n in by.most_common(5)]}


def label_table(case: Case, metric: str) -> list[dict]:
    mine = [s for s in case.series if s.metric == metric and seen_24h(s)]
    total = len({s.labels for s in mine})
    rows = []
    for name in sorted({k for s in mine for k, _ in s.labels}):
        rest = len({tuple(x for x in s.labels if x[0] != name) for s in mine})
        rows.append({"label": name, "distinct_values": len({s.label(name) for s in mine}),
                     "series_without_it": rest, "reduction": round(total / max(rest, 1), 1)})
    return sorted(rows, key=lambda r: -r["reduction"])


def churn(case: Case, metric: str) -> dict:
    mine = [s for s in case.series if s.metric == metric and seen_24h(s)]
    live = [s for s in mine if alive(s)]
    return {"metric": metric, "seen_24h": len(mine), "alive": len(live),
            "born_last_hour": len([s for s in mine if s.born < 60]),
            "dead_share": round(1 - len(live) / max(len(mine), 1), 3),
            "born_ratio": round(len([s for s in mine if s.born < 60]) / max(len(live), 1), 2)}


def twins(case: Case) -> dict:
    groups: dict[tuple, list[Series]] = {}
    for s in case.series:
        if s.label("prometheus_replica") is None:
            continue
        key = (s.metric, tuple(x for x in s.labels if x[0] != "prometheus_replica"))
        groups.setdefault(key, []).append(s)
    paired = sum(len(g) for g in groups.values() if len(g) > 1 and all(
        abs(a - b) <= 0.005 * max(abs(a), 1) for a, b in zip(g[0].values, g[1].values,
                                                            strict=True)))
    return {"series_with_replica_label": sum(len(g) for g in groups.values()),
            "twin_series": paired, "share": round(paired / max(len(case.series), 1), 3)}


def limits(case: Case) -> dict:
    limit = case.flags["-storage.maxHourlySeries"]
    live = len([s for s in case.series if active_1h(s)])
    return {"limit": limit, "active_1h": live, "usage": round(live / limit, 3)}

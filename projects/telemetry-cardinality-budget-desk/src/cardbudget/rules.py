"""Pipeline rules: parse, gate against everything that reads the data, apply to the enumerated series, price, and render as config."""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache

from . import fleet
from .fleet import BUCKETS, METRICS, Scenario

OPS = ("drop_label", "drop_metric", "keep_buckets", "hot_days")


class BadRule(ValueError):
    pass


def normalise(raw: object) -> list[dict]:
    if not isinstance(raw, list) or not 0 < len(raw) <= 20:
        raise BadRule("rules must be a list of 1 to 20 entries")
    out = []
    for item in raw:
        if not isinstance(item, dict) or item.get("op") not in OPS:
            raise BadRule(f"each rule needs an op out of {', '.join(OPS)}")
        op = item["op"]
        if op == "hot_days":
            days = item.get("days")
            if type(days) is not int or not 1 <= days <= 30:
                raise BadRule("hot_days needs days between 1 and 30")
            out.append({"op": op, "days": days})
            continue
        metric = item.get("metric")
        if not isinstance(metric, str) or metric not in METRICS:
            raise BadRule(f"unknown metric {str(metric)[:60]!r}")
        if op == "drop_metric":
            out.append({"op": op, "metric": metric})
        elif op == "drop_label":
            label = item.get("label")
            if label != "namespace" and label not in METRICS[metric]:
                raise BadRule(f"{metric} has no label {str(label)[:40]!r}")
            out.append({"op": op, "metric": metric, "label": label})
        else:
            keep = item.get("buckets")
            if "le" not in METRICS[metric] or not isinstance(keep, list) or not keep or any(str(b) not in BUCKETS for b in keep):
                raise BadRule("keep_buckets needs a histogram metric and buckets out of " + ", ".join(BUCKETS))
            out.append({"op": op, "metric": metric, "buckets": [b for b in BUCKETS if b in {str(x) for x in keep}]})
    return out


def check(sc: Scenario, rules: list[dict]) -> list[dict]:
    """Every way a rule set would blind a consumer or merge tenants."""
    findings = []

    def add(rule: str, consumer: str, why: str) -> None:
        findings.append({"rule": rule, "consumer": consumer, "why": why})

    for r in rules:
        if r["op"] == "drop_label" and r["label"] == "namespace":
            add("tenant-isolation", "all", f"removing namespace from {r['metric']} merges tenants: no per-tenant budget, billing or customer view")
            continue
        for c in sc.consumers:
            if r["op"] == "hot_days":
                if r["days"] < c.hot_days:
                    add("retention", c.id, f"{c.title} reads {c.hot_days} days of raw data; {r['days']} hot day(s) leaves it blind")
            elif r["metric"] != c.metric:
                continue
            elif r["op"] == "drop_metric":
                add("metric-in-use", c.id, f"{c.title} ({c.kind}) reads {c.metric}")
            elif r["op"] == "drop_label" and r["label"] in c.labels:
                add("label-in-use", c.id, f"{c.title} ({c.kind}) groups by {r['label']}")
            elif r["op"] == "keep_buckets" and (gone := [b for b in c.buckets if b not in r["buckets"]]):
                add("bucket-in-use", c.id, f"{c.title} ({c.kind}) needs the le={', '.join(gone)} bucket")
    return findings


def _count(rules: list[dict]) -> dict[tuple[str, str], int]:
    dropped = {r["metric"] for r in rules if r["op"] == "drop_metric"}
    out = {}
    for (metric, ns), rows in fleet.series().items():
        if metric in dropped:
            out[(metric, ns)] = 0
            continue
        labels = METRICS[metric]
        gone = {r["label"] for r in rules if r["op"] == "drop_label" and r["metric"] == metric}
        keep_idx = [i for i, lb in enumerate(labels) if lb not in gone]
        for r in rules:
            if r["op"] == "keep_buckets" and r["metric"] == metric and "le" not in gone:
                allowed, at = set(r["buckets"]), labels.index("le")
                rows = [row for row in rows if row[at] in allowed]
        out[(metric, ns)] = len({tuple(row[i] for i in keep_idx) for row in rows})
    return out


@lru_cache(maxsize=256)
def _cached(rules_json: str) -> dict:
    rules = json.loads(rules_json)
    counts = _count(rules)
    hot = min([r["days"] for r in rules if r["op"] == "hot_days"], default=fleet.HOT_DAYS)
    per_series = (fleet.USD_PER_1K_SERIES_MONTH + hot * fleet.USD_PER_1K_SERIES_HOT_DAY + fleet.COLD_USD_PER_1K_SERIES_MONTH) / 1000
    namespaces = []
    for ns in fleet.NAMESPACES:
        n = sum(v for (_, name), v in counts.items() if name == ns.name) * fleet.SCALE
        cost = n * per_series
        namespaces.append({"name": ns.name, "series": n, "usd_month": round(cost), "queries_day": ns.queries_per_day, "usd_per_1k_queries": round(cost / (ns.queries_per_day * 30) * 1000, 2)})
    metrics = sorted(({"metric": m, "series": sum(v for (name, _), v in counts.items() if name == m) * fleet.SCALE} for m in METRICS), key=lambda x: -x["series"])
    total = sum(n["series"] for n in namespaces)
    return {"series": total, "usd_month": sum(n["usd_month"] for n in namespaces), "usd_per_1k_series": round(per_series * 1000, 2), "hot_days": hot,
            "namespaces": namespaces, "metrics": metrics}


def measure(sc: Scenario, rules: list[dict]) -> dict:
    base = _cached(json.dumps(rules, sort_keys=True))
    namespaces = [{**n, "budget": sc.budgets[n["name"]], "within": n["series"] <= sc.budgets[n["name"]]} for n in base["namespaces"]]
    return {**base, "namespaces": namespaces, "within": sum(n["within"] for n in namespaces)}


def rules_hash(scenario_id: str, rules: list[dict]) -> str:
    return hashlib.sha256(json.dumps([scenario_id, rules], sort_keys=True).encode()).hexdigest()[:16]


def render(rules: list[dict]) -> str:
    """OpenTelemetry Collector processors plus Prometheus relabelling for the classic-histogram buckets."""
    drops = [r["metric"] for r in rules if r["op"] == "drop_metric"]
    labels: dict[str, set[str]] = {}
    for r in rules:
        if r["op"] == "drop_label":
            labels.setdefault(r["metric"], set()).add(r["label"])
    out = ["# otel-collector"]
    names = []
    if drops:
        out += ["processors:", "  filter/unused:", "    metrics:", "      metric:"] + [f"        - 'name == \"{m}\"'" for m in drops]
        names.append("filter/unused")
    if labels:
        if not drops:
            out.append("processors:")
        out += ["  metricstransform/aggregate:", "    transforms:"]
        for metric, gone in labels.items():
            keep = ["namespace"] + [lb for lb in METRICS[metric] if lb not in gone]
            agg = "max" if metric == "sticky_cache_size" else "sum"
            out += [f"      - include: {metric}", "        action: update", "        operations:", "          - action: aggregate_labels",
                    f"            label_set: [{', '.join(k for k in keep if k not in gone)}]", f"            aggregation_type: {agg}"]
        names.append("metricstransform/aggregate")
    if names:
        out += ["service:", "  pipelines:", "    metrics:", f"      processors: [memory_limiter, {', '.join(names)}, batch]"]
    buckets = [r for r in rules if r["op"] == "keep_buckets"]
    if buckets:
        out += ["", "# prometheus: metric_relabel_configs"]
        for r in buckets:
            gone = "|".join(b.replace(".", "\\.") for b in BUCKETS if b not in r["buckets"])
            out += ["- source_labels: [__name__, le]", f"  regex: '{r['metric']};({gone})'", "  action: drop"]
    for r in rules:
        if r["op"] == "hot_days":
            out += ["", f"# storage: keep raw blocks hot for {r['days']} day(s), then downsample to cold"]
    return "\n".join(out) if len(out) > 1 else "# no changes"

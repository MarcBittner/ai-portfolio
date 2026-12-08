"""Semantic layer: metric and dimension definitions, question parsing, SQL composition, and an
independent pure-Python reference used to verify any query result."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .warehouse import CHANNELS, PLANS, SEGMENTS, Warehouse

# family -> FROM clause
FROM = {
    "cust": "customers c",
    "ord": "orders o JOIN customers c ON c.customer_id = o.customer_id",
    "send": "sends s JOIN campaigns k ON k.campaign_id = s.campaign_id "
            "JOIN customers c ON c.customer_id = s.customer_id",
}

METRICS = {
    "customers": ("cust", "COUNT(*)", "Customers"),
    "avg_ltv": ("cust", "ROUND(AVG(c.ltv), 2)", "Average lifetime value"),
    "revenue": ("ord", "ROUND(SUM(o.amount), 2)", "Order revenue"),
    "orders": ("ord", "COUNT(*)", "Orders"),
    "open_rate": ("send", "ROUND(100.0 * SUM(s.opened) / COUNT(*), 2)", "Open rate %"),
    "click_rate": ("send", "ROUND(100.0 * SUM(s.clicked) / COUNT(*), 2)", "Click rate %"),
    "conversion_rate": ("send", "ROUND(100.0 * SUM(s.converted) / COUNT(*), 2)",
                        "Conversion rate %"),
    "campaign_revenue": ("send", "ROUND(SUM(s.revenue), 2)", "Campaign revenue"),
}

DIMS = {
    ("cust", "segment"): "c.segment", ("cust", "region"): "c.region", ("cust", "plan"): "c.plan",
    ("cust", "month"): "substr(c.signup_date, 1, 7)",
    ("ord", "segment"): "c.segment", ("ord", "region"): "c.region", ("ord", "plan"): "c.plan",
    ("ord", "month"): "substr(o.order_date, 1, 7)", ("ord", "channel"): "o.source",
    ("send", "segment"): "c.segment", ("send", "region"): "c.region", ("send", "plan"): "c.plan",
    ("send", "channel"): "k.channel", ("send", "campaign"): "k.name",
}

FILTER_COL = {
    "cust": {"segment": "c.segment", "region": "c.region", "plan": "c.plan"},
    "ord": {"segment": "c.segment", "region": "c.region", "plan": "c.plan"},
    "send": {"segment": "c.segment", "region": "c.region", "plan": "c.plan", "channel": "k.channel"},
}

_METRIC_WORDS = [
    ("campaign_revenue", r"campaign revenue|revenue (from|by) campaigns?|revenue per campaign"),
    ("conversion_rate", r"conversion|converts?|converting"),
    ("click_rate", r"click"),
    ("open_rate", r"open rate|opens?\b|opened"),
    ("avg_ltv", r"ltv|lifetime value"),
    ("orders", r"\borders?\b"),
    ("revenue", r"revenue|sales|spend"),
    ("customers", r"customers?|audience|users?|people|how many"),
]
_DIM_WORDS = {
    "month": r"month|monthly|trend|over time",
    "campaign": r"campaigns?",
    "channel": r"channels?",
    "segment": r"segments?",
    "region": r"regions?|geograph\w*|countr\w*",
    "plan": r"plans?|tiers?",
}
_FILTER_VALUES = {
    "segment": {s: rf"\b{s}\b" for s in SEGMENTS},
    "region": {"na-west": r"na-west|west coast|north america west", "na-east": r"na-east|east coast",
               "emea": r"emea|europe", "apac": r"apac|asia"},
    "plan": {p: rf"\b{p}\b (plan|tier|users?|customers?)|\bon the {p}\b" for p in PLANS},
    "channel": {c: rf"\b{c}\b" for c in CHANNELS},
}


@dataclass
class Intent:
    metric: str | None
    dimension: str | None
    filters: dict[str, str] = field(default_factory=dict)
    opted_in: bool = False
    confidence: float = 0.0
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"metric": self.metric, "dimension": self.dimension, "filters": self.filters,
                "opted_in": self.opted_in, "confidence": round(self.confidence, 2),
                "notes": self.notes}


def parse(question: str) -> Intent:
    q = question.lower()
    metric = None
    for name, rx in _METRIC_WORDS:
        if re.search(rx, q):
            metric = name
            break
    notes = []
    filters: dict[str, str] = {}
    for key, values in _FILTER_VALUES.items():
        for val, rx in values.items():
            if re.search(rx, q):
                filters[key] = val
                break
    opted = bool(re.search(r"opted[- ]?in|opt[- ]?in|subscribed|reachable|can (we )?(email|contact)", q))
    dim = None
    m = re.search(r"\b(?:by|per|for each|across|each|broken down by|split by)\s+(?:the\s+)?(\w+)", q)
    hint = m.group(1) if m else ""
    for d, rx in _DIM_WORDS.items():
        if hint and re.fullmatch(rx, hint):
            dim = d
            break
    if dim is None and re.search(_DIM_WORDS["month"], q):
        dim = "month"
    if dim is None and metric in ("open_rate", "click_rate", "conversion_rate", "campaign_revenue") \
            and re.search(r"best|top|which|highest|worst|lowest", q):
        dim = "campaign" if "campaign" in q else "channel"
    if dim is None and re.search(r"best|top|which|highest|worst|lowest", q):
        for d in ("campaign", "channel", "segment", "region", "plan"):
            if re.search(_DIM_WORDS[d], q):
                dim = d
                break
    if dim in filters:
        del filters[dim]
    if metric is None:
        return Intent(None, None, filters, opted, 0.0, ["no metric recognised"])
    fam = METRICS[metric][0]
    if dim and (fam, dim) not in DIMS:
        notes.append(f"{dim} is not available for {metric}; showing the total instead")
        dim = None
    for k in list(filters):
        if k not in FILTER_COL[fam]:
            notes.append(f"filter {k}={filters.pop(k)} does not apply to {metric}")
    conf = 0.55
    if dim or re.search(r"how many|total|overall|count|number of", q) or filters:
        conf = 0.9
    if metric == "customers" and not dim and not filters and not re.search(r"how many|total", q):
        conf = 0.5
    return Intent(metric, dim, filters, opted, conf, notes)


def build_sql(it: Intent) -> str:
    fam, expr, _ = METRICS[it.metric]
    where = [f"{FILTER_COL[fam][k]} = '{v}'" for k, v in sorted(it.filters.items())]
    if it.opted_in:
        where.append("c.email_opt_in = 1")
    w = f" WHERE {' AND '.join(where)}" if where else ""
    if it.dimension:
        d = DIMS[(fam, it.dimension)]
        order = "1" if it.dimension == "month" else "value DESC, 1"
        return (f"SELECT {d} AS {it.dimension}, {expr} AS value FROM {FROM[fam]}{w} "
                f"GROUP BY 1 ORDER BY {order}")
    return f"SELECT {expr} AS value FROM {FROM[fam]}{w}"


def metric_label(metric: str) -> str:
    return METRICS[metric][2]


# ---------- independent reference (no SQL) ----------

def _rows(wh: Warehouse, it: Intent):
    fam = METRICS[it.metric][0]
    cust = {c[0]: c for c in wh.raw["customers"]}
    camp = {c[0]: c for c in wh.raw["campaigns"]}
    out = []
    if fam == "cust":
        for c in wh.raw["customers"]:
            out.append({"c": c, "o": None, "s": None, "k": None})
    elif fam == "ord":
        for o in wh.raw["orders"]:
            out.append({"c": cust[o[1]], "o": o, "s": None, "k": None})
    else:
        for s in wh.raw["sends"]:
            out.append({"c": cust[s[2]], "o": None, "s": s, "k": camp[s[1]]})
    return fam, out


def _col(r, which):
    c = r["c"]
    return {"c.segment": c[1], "c.region": c[2], "c.plan": c[3],
            "k.channel": r["k"][2] if r["k"] else None,
            "k.name": r["k"][1] if r["k"] else None,
            "o.source": r["o"][4] if r["o"] else None}[which]


def reference(wh: Warehouse, it: Intent) -> dict[str, float]:
    fam, rows = _rows(wh, it)
    keep = []
    for r in rows:
        if any(_col(r, FILTER_COL[fam][k]) != v for k, v in it.filters.items()):
            continue
        if it.opted_in and not r["c"][6]:
            continue
        keep.append(r)
    groups: dict[str, list] = {}
    for r in keep:
        if it.dimension is None:
            key = "value"
        elif it.dimension == "month":
            key = (r["c"][4] if fam == "cust" else r["o"][2])[:7]
        else:
            key = _col(r, DIMS[(fam, it.dimension)])
        groups.setdefault(key, []).append(r)
    return {k: _agg(it.metric, v) for k, v in groups.items()}


def _agg(metric, rs):
    n = len(rs)
    if metric == "customers":
        return n
    if metric == "avg_ltv":
        return round(sum(r["c"][5] for r in rs) / n, 2)
    if metric == "revenue":
        return round(sum(r["o"][3] for r in rs), 2)
    if metric == "orders":
        return n
    if metric == "campaign_revenue":
        return round(sum(r["s"][6] for r in rs), 2)
    idx = {"open_rate": 3, "click_rate": 4, "conversion_rate": 5}[metric]
    return round(100.0 * sum(r["s"][idx] for r in rs) / n, 2)


def result_map(columns: list[str], rows: list[list]) -> dict[str, float]:
    if columns == ["value"]:
        return {"value": rows[0][0]} if rows and rows[0][0] is not None else {}
    return {str(r[0]): r[-1] for r in rows}


def maps_equal(a: dict, b: dict, tol: float = 0.011) -> bool:
    if set(a) != set(b):
        return False
    return all(abs(float(a[k]) - float(b[k])) <= tol for k in a)

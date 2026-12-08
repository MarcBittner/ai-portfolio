"""The only thing a planner may produce is a Spec. Code validates it against a whitelist and
compiles it to parameterised SQL; the tenant predicate is added here, from the token, never
from the spec."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

from embedded_analytics.data import RAILS, REGIONS, STATUSES, TODAY

METRICS = {
    "count": ("Transfers", "COUNT(*)"),
    "volume": ("Volume (USD)", "ROUND(SUM(amount), 2)"),
    "fees": ("Fees (USD)", "ROUND(SUM(fee), 2)"),
    "avg_amount": ("Average amount (USD)", "ROUND(AVG(amount), 2)"),
    "failure_rate": ("Failure rate (%)", "ROUND(100.0 * SUM(status = 'failed') / COUNT(*), 2)"),
}
_DOW = "((CAST(strftime('%w', created_at) AS INTEGER) + 6) % 7)"
DIMS = {
    "rail": "rail",
    "region": "region",
    "status": "status",
    "customer": "customer",
    "day": "created_at",
    "week": f"date(created_at, '-' || {_DOW} || ' days')",
    "month": "substr(created_at, 1, 7)",
}
TIME_DIMS = {"day", "week", "month"}
FILTER_VALUES = {"status": STATUSES, "rail": RAILS, "region": REGIONS}
KEYS = {"metric", "group_by", "filters", "days", "order", "limit"}
MAX_LIMIT = 50


class SpecError(ValueError):
    pass


@dataclass
class Spec:
    metric: str
    group_by: str | None = None
    filters: dict[str, str] = field(default_factory=dict)
    days: int | None = None
    order: str | None = None
    limit: int | None = None

    def to_dict(self) -> dict:
        return {"metric": self.metric, "group_by": self.group_by, "filters": dict(self.filters),
                "days": self.days, "order": self.order, "limit": self.limit}


def validate(raw: object) -> Spec:
    if not isinstance(raw, dict):
        raise SpecError("the plan is not an object")
    if extra := set(raw) - KEYS:
        raise SpecError(f"unknown field {sorted(extra)[0]!r}")
    metric = raw.get("metric")
    if metric not in METRICS:
        raise SpecError(f"unknown metric {metric!r}")
    group_by = raw.get("group_by")
    if group_by is not None and group_by not in DIMS:
        raise SpecError(f"unknown dimension {group_by!r}")
    filters = raw.get("filters") or {}
    if not isinstance(filters, dict):
        raise SpecError("filters must be an object")
    for k, v in filters.items():
        if k not in FILTER_VALUES:
            raise SpecError(f"cannot filter on {k!r}")
        if v not in FILTER_VALUES[k]:
            raise SpecError(f"{v!r} is not a value of {k}")
    if metric == "failure_rate" and "status" in filters:
        raise SpecError("failure rate cannot be filtered by status")
    days = raw.get("days")
    if days is not None and (isinstance(days, bool) or not isinstance(days, int)
                             or not 1 <= days <= 366):
        raise SpecError("days must be an integer from 1 to 366")
    order = raw.get("order")
    if order not in (None, "asc", "desc"):
        raise SpecError("order must be asc or desc")
    limit = raw.get("limit")
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int)
                              or not 1 <= limit <= MAX_LIMIT):
        raise SpecError(f"limit must be an integer from 1 to {MAX_LIMIT}")
    return Spec(metric, group_by, dict(filters), days, order, limit)


def compile_sql(spec: Spec, tenant_id: str) -> tuple[str, list]:
    label = METRICS[spec.metric][1]
    where, params = ["tenant_id = ?"], [tenant_id]
    for k in sorted(spec.filters):
        where.append(f"{k} = ?")
        params.append(spec.filters[k])
    if spec.days:
        where.append("created_at > ?")
        params.append((TODAY - timedelta(days=spec.days)).isoformat())
    sql = (f"SELECT {DIMS[spec.group_by] + ' AS grp, ' if spec.group_by else ''}"
           f"{label} AS value FROM transfers WHERE {' AND '.join(where)}")
    if spec.group_by:
        sql += " GROUP BY grp"
        if spec.group_by in TIME_DIMS and not spec.order:
            sql += " ORDER BY grp ASC"
        else:
            sql += f" ORDER BY value {'ASC' if spec.order == 'asc' else 'DESC'}, grp ASC"
        limit = spec.limit or (12 if spec.group_by == "customer" else None)
        if limit:
            sql += f" LIMIT {int(limit)}"
    return sql, params


def render(sql: str, params: list) -> str:
    out = sql
    for p in params:
        out = out.replace("?", repr(p) if isinstance(p, str) else str(p), 1)
    return out


def chart_kind(spec: Spec) -> str:
    if not spec.group_by:
        return "number"
    return "line" if spec.group_by in TIME_DIMS else "bar"


def describe(spec: Spec) -> str:
    name = METRICS[spec.metric][0]
    parts = [name]
    if spec.group_by:
        parts.append(f"by {spec.group_by}")
    for k, v in sorted(spec.filters.items()):
        parts.append(f"where {k} = {v}")
    parts.append(f"last {spec.days} days" if spec.days else "all time (Jan 1 to Jun 30 2026)")
    return ", ".join(parts)

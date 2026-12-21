"""The semantic layer: the only way the agent reaches data. Metrics and dimensions are defined once here;
SQL is compiled from them with bound parameters, so the model never writes SQL."""
from dataclasses import dataclass

from . import data


@dataclass(frozen=True)
class Metric:
    name: str
    label: str
    sql: str
    unit: str
    description: str
    synonyms: tuple[str, ...]


@dataclass(frozen=True)
class Dimension:
    name: str
    column: str
    values: tuple[str, ...]
    synonyms: tuple[str, ...]


METRICS = {
    m.name: m
    for m in [
        Metric("revenue", "Revenue", "SUM(revenue)", "usd", "Net sales in US dollars.", ("revenue", "sales", "net sales")),
        Metric("units", "Units sold", "SUM(units)", "count", "Units shipped.", ("units", "volume", "units sold")),
        Metric(
            "gross_margin_pct",
            "Gross margin %",
            "100.0 * (SUM(revenue) - SUM(cost)) / SUM(revenue)",
            "pct",
            "Revenue minus cost of goods, as a share of revenue. Certified definition: never averaged across rows.",
            ("margin", "gross margin", "profitability"),
        ),
        Metric("avg_price", "Average price", "SUM(revenue) / SUM(units)", "usd", "Revenue per unit.", ("price", "average price", "asp")),
    ]
}

DIMENSIONS = {
    d.name: d
    for d in [
        Dimension("region", "region", tuple(data.REGIONS), ("region", "regions", "territory")),
        Dimension("category", "category", tuple(data.CATEGORIES), ("category", "categories", "product", "products")),
        Dimension("channel", "channel", tuple(data.CHANNELS), ("channel", "channels")),
        Dimension("quarter", "quarter", tuple(data.QUARTERS), ("quarter", "quarters")),
    ]
}

ROW_CAP = 50


class SemanticError(ValueError):
    pass


def compile_query(metric: str, by=(), filters=None, order="desc", limit=ROW_CAP):
    if metric not in METRICS:
        raise SemanticError(f"unknown metric {metric!r}")
    by = list(by)
    for d in by:
        if d not in DIMENSIONS:
            raise SemanticError(f"unknown dimension {d!r}")
    params: list = []
    where = []
    for dim, vals in (filters or {}).items():
        if dim not in DIMENSIONS:
            raise SemanticError(f"unknown dimension {dim!r}")
        vals = [vals] if isinstance(vals, str) else list(vals)
        bad = [v for v in vals if v not in DIMENSIONS[dim].values]
        if bad or not vals:
            raise SemanticError(f"{dim} has no value {bad[0] if bad else ''!r}")
        where.append(f"{DIMENSIONS[dim].column} IN ({','.join('?' * len(vals))})")
        params += vals
    if order not in ("asc", "desc"):
        raise SemanticError("order must be asc or desc")
    limit = max(1, min(int(limit), ROW_CAP))
    cols = ", ".join(DIMENSIONS[d].column for d in by)
    select = (cols + ", " if cols else "") + f"{METRICS[metric].sql} AS value"
    sql = f"SELECT {select} FROM sales"
    if where:
        sql += " WHERE " + " AND ".join(where)
    if by:
        sql += f" GROUP BY {cols} ORDER BY value {order.upper()}, {cols} LIMIT {limit}"
    return sql, params


def run(con, metric, by=(), filters=None, order="desc", limit=ROW_CAP):
    sql, params = compile_query(metric, by, filters, order, limit)
    cur = con.execute(sql, params)
    names = [c[0] for c in cur.description]
    rows = [dict(zip(names, r)) for r in cur.fetchall()]
    return sql, params, rows


def catalog():
    return {
        "metrics": [
            {"name": m.name, "label": m.label, "unit": m.unit, "description": m.description, "sql": m.sql}
            for m in METRICS.values()
        ],
        "dimensions": [{"name": d.name, "values": list(d.values)} for d in DIMENSIONS.values()],
    }

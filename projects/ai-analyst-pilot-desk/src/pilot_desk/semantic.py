"""dbt-style semantic layer: the only metrics, dimensions and filters the analyst may use."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import warehouse

METRICS = {
    "revenue": {"expr": "round(sum(case when o.status='complete' then o.amount_usd else 0 end), 2)",
                "description": "Completed order value, returns excluded", "words": ["revenue", "sales"]},
    "orders": {"expr": "count(*)", "description": "Orders placed, any status",
               "words": ["orders", "order count", "number of orders"]},
    "average_order_value": {"expr": "round(avg(case when o.status='complete' then o.amount_usd end), 2)",
                            "description": "Mean completed order value",
                            "words": ["average order value", "aov", "average order"]},
    "return_rate": {"expr": "round(100.0 * sum(o.status='returned') / count(*), 2)",
                    "description": "Percent of orders returned", "words": ["return rate", "returns", "returned"]},
    "active_customers": {"expr": "count(distinct o.customer_id)", "description": "Customers with an order",
                         "words": ["active customers", "customers"]},
}
DIMENSIONS = {
    "region": {"expr": "c.region", "values": warehouse.REGIONS, "words": ["region"]},
    "segment": {"expr": "c.segment", "values": warehouse.SEGMENTS, "words": ["segment", "customer type"]},
    "category": {"expr": "o.category", "values": warehouse.CATEGORIES, "words": ["category", "product line"]},
    "channel": {"expr": "o.channel", "values": warehouse.CHANNELS, "words": ["channel"]},
    "month": {"expr": "substr(o.order_date, 1, 7)", "values": [], "words": ["month", "monthly", "trend"]},
}
PERIODS = {"q1": ("2026-01-01", "2026-03-31"), "q2": ("2026-04-01", "2026-06-30"),
           "q3": ("2026-07-01", "2026-09-30")}
# Concepts people ask for that this warehouse does not model. Code abstains on them whatever the model says.
NOT_MODELLED = {"margin": "no cost data is synced", "profit": "no cost data is synced",
                "churn": "no churn definition is agreed", "inventory": "the inventory system is not connected",
                "stock": "the inventory system is not connected", "forecast": "the layer holds actuals only",
                "predict": "the layer holds actuals only", "nps": "no survey source is connected",
                "pipeline": "the CRM is not connected", "invoice": "the billing system is not connected",
                "shipping": "no shipment source is connected", "delivery": "no shipment source is connected"}


@dataclass
class Plan:
    metric: str
    group_by: str | None = None
    filters: dict[str, str] = field(default_factory=dict)
    period: str | None = None

    def as_dict(self) -> dict:
        return {"metric": self.metric, "group_by": self.group_by, "filters": self.filters, "period": self.period}


def has_word(text: str, word: str) -> bool:
    return re.search(rf"\b{re.escape(word.lower())}s?\b", text.lower()) is not None


def mentioned_values(question: str) -> dict[str, str]:
    return {d: v for d, spec in DIMENSIONS.items() for v in spec["values"] if has_word(question, v)}


def mentioned_period(question: str) -> str | None:
    return next((p for p in PERIODS if has_word(question, p)), None)


def compile_sql(plan: Plan) -> tuple[str, tuple]:
    select, params, where = [], [], []
    if plan.group_by:
        select.append(f"{DIMENSIONS[plan.group_by]['expr']} as {plan.group_by}")
    select.append(f"{METRICS[plan.metric]['expr']} as {plan.metric}")
    for dim, value in sorted(plan.filters.items()):
        where.append(f"{DIMENSIONS[dim]['expr']} = ?")
        params.append(value)
    if plan.period:
        where.append("o.order_date between ? and ?")
        params.extend(PERIODS[plan.period])
    sql = "select " + ", ".join(select) + " from orders o join customers c using (customer_id)"
    if where:
        sql += " where " + " and ".join(where)
    if plan.group_by:
        sql += " group by 1 order by " + ("1" if plan.group_by == "month" else "2 desc")
    return sql, tuple(params)


def to_yaml() -> str:
    out = ["semantic_models:", "  - name: orders", "    model: ref('fct_orders')", "    dimensions:"]
    out += [f"      - name: {d}" for d in DIMENSIONS]
    out.append("metrics:")
    for name, m in METRICS.items():
        out += [f"  - name: {name}", f"    description: {m['description']}", f"    expr: \"{m['expr']}\""]
    return "\n".join(out) + "\n"

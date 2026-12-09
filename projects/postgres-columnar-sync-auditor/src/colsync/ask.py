"""English question to SQL, run on the warehouse and checked against Postgres."""

from __future__ import annotations

import re
from decimal import Decimal

import sqlglot
from sqlglot import exp

from . import llm

SAMPLES = {
    "How much revenue did paid orders bring in per region?":
        "SELECT region, sum(amount_cents) AS revenue_cents FROM orders "
        "WHERE status = 'paid' GROUP BY region ORDER BY region",
    "How many orders are in each status?":
        "SELECT status, count(*) AS orders FROM orders GROUP BY status ORDER BY status",
    "Which 3 customers spent the most?":
        "SELECT customer_id, sum(amount_cents) AS spent_cents FROM orders GROUP BY customer_id "
        "ORDER BY spent_cents DESC, customer_id LIMIT 3",
}
_FUNCTIONS = (exp.Sum, exp.Count, exp.Avg, exp.Min, exp.Max, exp.Round, exp.Coalesce,
              exp.And, exp.Or, exp.Case, exp.If, exp.Cast)


class Refused(Exception):
    pass


def guard(sql: str, columns: list[str]) -> str:
    """One read-only SELECT over `orders`; anything else is refused before either database."""
    try:
        parsed = sqlglot.parse(sql, read="postgres")
    except sqlglot.errors.SqlglotError as exc:
        raise Refused(f"not valid SQL: {str(exc)[:120]}") from exc
    if len(parsed) != 1 or not isinstance(parsed[0], exp.Select):
        raise Refused("only a single SELECT statement is allowed")
    tree = parsed[0]
    if tree.args.get("with_") or tree.args.get("with") or tree.args.get("into"):
        raise Refused("WITH and INTO are not allowed")
    for table in tree.find_all(exp.Table):
        if table.name != "orders" or table.db or table.catalog:
            raise Refused(f"unknown table {table.sql()}")
    for fn in tree.find_all(exp.Func):
        if not isinstance(fn, _FUNCTIONS):
            raise Refused(f"function not allowed: {fn.sql()[:40]}")
    aliases = {a.alias for a in tree.find_all(exp.Alias)}
    for col in tree.find_all(exp.Column):
        if col.name not in columns and col.name not in aliases:
            raise Refused(f"unknown column {col.name}")
    return tree.sql(dialect="postgres")


def referenced(sql: str, columns: list[str]) -> list[str]:
    tree = sqlglot.parse_one(sql, read="postgres")
    if list(tree.find_all(exp.Star)) and not tree.find(exp.Count):
        return columns
    used = {c.name for c in tree.find_all(exp.Column)}
    return [c for c in columns if c in used]


def normalise(rows: list[tuple]) -> list[tuple]:
    def one(v):
        return round(float(v), 4) if isinstance(v, (Decimal, float)) else v
    return sorted((tuple(one(v) for v in r) for r in rows), key=repr)


def write_sql(question: str, columns: list[str], visitor: str = "", chat=None) -> dict:
    system = ("Reply with one PostgreSQL SELECT and nothing else. One table: orders("
              f"{', '.join(columns)}). status is one of paid, pending, refunded. "
              "region is one of amer, emea, apac. Money is in cents.")
    try:
        reply = (chat or llm.chat)(system, question, visitor=visitor, max_tokens=100)
    except llm.GatewayUnavailable as exc:
        if question in SAMPLES:
            return {"sql": SAMPLES[question], "source": "saved sample query",
                    "detail": f"model unavailable: {exc}"}
        raise Refused(f"the model is unavailable and this is not a sample question: {exc}") from exc
    text = re.sub(r"```(?:sql)?", "", reply["text"]).strip()
    match = re.search(r"\b(select|delete|drop|update|insert|with)\b.*", text, re.I | re.S)
    sql = (match[0] if match else text).split(";")[0].strip()
    return {"sql": sql, "source": "model", "tier": reply["tier"], "model": reply["model"],
            "label": reply["label"]}

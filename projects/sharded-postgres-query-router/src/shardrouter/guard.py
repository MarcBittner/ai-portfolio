"""A model proposal is two SELECT statements: scatter (runs on each shard) and merge (runs over
the gathered rows as table `partials`). Anything else is rejected before it runs."""

from __future__ import annotations

import sqlglot
from sqlglot import exp

from shardrouter.data import KNOWN_TABLES


class Rejected(Exception):
    pass


def _select(sql: str, what: str) -> exp.Expression:
    if not isinstance(sql, str) or not sql.strip():
        raise Rejected(f"{what} SQL is missing")
    try:
        stmts = sqlglot.parse(sql, dialect="postgres")
    except sqlglot.errors.SqlglotError as exc:
        raise Rejected(f"{what} SQL does not parse: {str(exc)[:80]}") from exc
    if len(stmts) != 1 or stmts[0] is None:
        raise Rejected(f"{what} must be exactly one statement")
    tree = stmts[0]
    if not isinstance(tree, exp.Select):
        raise Rejected(f"{what} must be a SELECT, got {type(tree).__name__}")
    return tree


def check_scatter_merge(scatter: str, merge: str) -> None:
    s = _select(scatter, "scatter")
    m = _select(merge, "merge")
    bad = {t.name for t in s.find_all(exp.Table)} - KNOWN_TABLES
    if bad:
        raise Rejected(f"scatter reads unknown table {sorted(bad)[0]}")
    cte = {c.alias for c in m.find_all(exp.CTE)}
    tables = {t.name for t in m.find_all(exp.Table)} - cte
    if tables != {"partials"}:
        raise Rejected("merge may read only the gathered table `partials`")

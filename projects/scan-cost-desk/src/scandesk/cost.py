"""What a query reads: partitions kept by its dt filters, and the bytes of the columns it names."""
import datetime as dt
import operator

from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.pushdown_predicates import pushdown_predicates
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

from scandesk.warehouse import PARTITIONED, SCALE, Warehouse

USD_PER_TB = 5.0
MIN_BYTES = 10 * 1024 * 1024
COMPARE = {exp.EQ: operator.eq, exp.NEQ: operator.ne, exp.LT: operator.lt, exp.LTE: operator.le, exp.GT: operator.gt, exp.GTE: operator.ge}


def _date(node) -> dt.date | None:
    if isinstance(node, exp.Cast | exp.Date):
        node = node.this
    if isinstance(node, exp.Literal) and node.is_string:
        try:
            return dt.date.fromisoformat(node.this)
        except ValueError:
            return None
    return None


def _keeps(node, day: dt.date) -> bool | None:
    """Whether a dt condition keeps this day; None when it cannot be worked out."""
    if isinstance(node, exp.Paren):
        return _keeps(node.this, day)
    if isinstance(node, exp.Not):
        inner = _keeps(node.this, day)
        return None if inner is None else not inner
    if isinstance(node, exp.And | exp.Or):
        a, b = _keeps(node.this, day), _keeps(node.expression, day)
        if a is None or b is None:
            return None
        return (a and b) if isinstance(node, exp.And) else (a or b)
    if type(node) in COMPARE:
        left, right = node.this, node.expression
        if isinstance(left, exp.Column) and (value := _date(right)):
            return COMPARE[type(node)](day, value)
        if isinstance(right, exp.Column) and (value := _date(left)):
            return COMPARE[type(node)](value, day)
        return None
    if isinstance(node, exp.Between) and isinstance(node.this, exp.Column):
        low, high = _date(node.args["low"]), _date(node.args["high"])
        return low <= day <= high if low and high else None
    if isinstance(node, exp.In) and isinstance(node.this, exp.Column) and node.expressions:
        values = [_date(v) for v in node.expressions]
        return day in values if all(values) else None
    return None


def _and_parts(node):
    if node is None:
        return []
    if isinstance(node, exp.Paren):
        return _and_parts(node.this)
    if isinstance(node, exp.And):
        return _and_parts(node.this) + _and_parts(node.expression)
    return [node]


def _filters(select: exp.Expression, alias: str) -> list[exp.Expression]:
    """Conjuncts that look only at this table's dt, so whole partitions can be skipped."""
    where = select.args.get("where")
    parts = _and_parts(where.this if where else None)
    for join in select.args.get("joins") or []:
        side = (join.side or "").upper()
        if not side or (side == "LEFT" and join.this.alias_or_name == alias):
            parts += _and_parts(join.args.get("on"))
    keep = []
    for p in parts:
        cols = list(p.find_all(exp.Column))
        if cols and all(c.table == alias and c.name == "dt" for c in cols) and not p.find(exp.Query):
            keep.append(p)
    return keep


def analyse(warehouse: Warehouse, tree: exp.Query) -> dict:
    try:
        q = pushdown_predicates(qualify(tree.copy(), schema=warehouse.schema, dialect="duckdb"))
        scopes = traverse_scope(q)
    except (SqlglotError, RecursionError) as e:
        raise ValueError("Cannot work out what this reads: " + str(e).split("\n")[0][:200]) from None
    scans, findings = [], []
    for scope in scopes:
        here = []
        for alias, source in scope.sources.items():
            if not isinstance(source, exp.Table) or source.name not in warehouse.schema:
                continue
            name = source.name
            columns = sorted({c.name for c in scope.columns if c.table == alias and c.name in warehouse.schema[name]})
            if name not in PARTITIONED:
                continue
            days = warehouse.days
            for part in _filters(scope.expression, alias):
                kept = [_keeps(part, d) for d in days]
                if None in kept:
                    findings.append(f"{name}: a dt condition is written in a way this tool cannot work out, so it is not counted: {part.sql(dialect='duckdb')[:80]}")
                else:
                    days = [d for d, keep in zip(days, kept, strict=True) if keep]
            data_columns = [c for c in columns if c != "dt"]
            size = sum(warehouse.bytes[name].get(c, {}).get(d, 0) for c in data_columns for d in days) * SCALE
            scans.append({"table": name, "partitions": len(days), "of": len(warehouse.days), "columns": data_columns, "bytes": size})
            here.append(alias)
            if len(days) == len(warehouse.days):
                hint = " It filters on event_ts, which is not the partition column." if "event_ts" in columns else ""
                findings.append(f"{name}: no filter on dt, so all {len(days)} partitions are read.{hint}")
            if "raw_payload" in columns:
                by_column = {c: sum(warehouse.bytes[name][c].get(d, 0) for d in days) for c in data_columns}
                share = round(100 * by_column["raw_payload"] / max(1, sum(by_column.values())))
                findings.append(f"{name}: raw_payload is read and is {share}% of this scan. Name only the columns you use.")
        if len(here) > 1:
            joined = [e for j in scope.expression.args.get("joins") or [] for e in _and_parts(j.args.get("on"))]
            where = scope.expression.args.get("where")
            joined += _and_parts(where.this if where else None)
            on_day = any(isinstance(e, exp.EQ) and {getattr(e.this, "name", ""), getattr(e.expression, "name", "")} == {"dt"} for e in joined)
            if not on_day:
                findings.append("Two daily tables are joined without dt = dt: every row meets every day of the other table, so counts and sums are multiplied.")
    total = sum(s["bytes"] for s in scans)
    billed = max(total, MIN_BYTES) if scans else 0
    return {"scans": scans, "bytes": total, "usd_per_run": billed / 1024**4 * USD_PER_TB, "findings": list(dict.fromkeys(findings))}

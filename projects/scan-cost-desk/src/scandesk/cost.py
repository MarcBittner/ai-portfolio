"""What a query reads: partitions kept by its dt filters, and the bytes of the columns it names."""
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.pushdown_predicates import pushdown_predicates
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

from scandesk.warehouse import PARTITIONED, SCALE, Warehouse

USD_PER_TB = 5.0
MIN_BYTES = 10 * 1024 * 1024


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
    except SqlglotError as e:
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
            parts = _filters(scope.expression, alias)
            if parts:
                cond = " AND ".join(p.transform(lambda n: exp.column("dt") if isinstance(n, exp.Column) else n).sql(dialect="duckdb") for p in parts)
                _, rows = warehouse.run(f"SELECT dt FROM (SELECT unnest(?::DATE[]) AS dt) WHERE {cond}", [days], limit=len(days) + 1)
                days = [r[0] for r in rows]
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

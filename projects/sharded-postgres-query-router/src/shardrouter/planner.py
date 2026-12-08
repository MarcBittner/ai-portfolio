"""Plans a SQL statement over hash-sharded tables. Pure code: no model involved.

kind: direct (one shard, SQL passes through), scatter (every or several shards, partial
aggregates merged at the router), rewrite (valid SQL the planner cannot decompose), blocked."""

from __future__ import annotations

from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp

from shardrouter.data import REPLICATED, SHARD_KEY, SHARDED, shard_of

KNOWN = set(SHARDED) | set(REPLICATED)
SUPPORTED_AGGS = (exp.Count, exp.Sum, exp.Min, exp.Max, exp.Avg)


@dataclass
class Plan:
    kind: str
    shards: list[int] = field(default_factory=list)
    scatter_sql: str = ""
    merge_sql: str = ""
    reasons: list[str] = field(default_factory=list)
    executes: bool = True

    def dump(self) -> dict:
        return {"kind": self.kind, "shards": self.shards, "scatter_sql": self.scatter_sql,
                "merge_sql": self.merge_sql, "reasons": self.reasons, "executes": self.executes}


def parse(sql: str) -> exp.Expression:
    return sqlglot.parse_one(sql, dialect="postgres")


def _conjuncts(where: exp.Expression | None) -> list[exp.Expression]:
    if where is None:
        return []
    node = where.this
    out, stack = [], [node]
    while stack:
        n = stack.pop()
        if isinstance(n, exp.And):
            stack += [n.left, n.right]
        else:
            out.append(n)
    return out


def _is_key(col: exp.Expression) -> bool:
    return isinstance(col, exp.Column) and col.name == SHARD_KEY


def _lit_ints(nodes) -> list[int] | None:
    vals = []
    for n in nodes:
        if isinstance(n, exp.Literal) and not n.is_string:
            vals.append(int(n.name))
        else:
            return None
    return vals


def key_shards(where: exp.Expression | None, n: int) -> list[int] | None:
    for c in _conjuncts(where):
        vals = None
        if isinstance(c, exp.EQ):
            if _is_key(c.left):
                vals = _lit_ints([c.right])
            elif _is_key(c.right):
                vals = _lit_ints([c.left])
        elif isinstance(c, exp.In) and _is_key(c.this) and not c.args.get("query"):
            vals = _lit_ints(c.expressions)
        if vals:
            return sorted({shard_of(v, n) for v in vals})
    return None


def _tables(tree: exp.Expression) -> set[str]:
    ctes = {c.alias for c in tree.find_all(exp.CTE)}
    return {t.name for t in tree.find_all(exp.Table)} - ctes


def _joins_ok(sel: exp.Select) -> str | None:
    aliases = {}
    for t in sel.find_all(exp.Table):
        aliases[t.alias_or_name] = t.name
    for j in sel.args.get("joins") or []:
        name = j.this.name if isinstance(j.this, exp.Table) else ""
        if name in REPLICATED:
            continue
        on = j.args.get("on")
        eqs = [c for c in _conjuncts(exp.Where(this=on))] if on is not None else []
        if not any(isinstance(c, exp.EQ) and _is_key(c.left) and _is_key(c.right) for c in eqs):
            return (f"join with {name or 'a subquery'} is not on {SHARD_KEY}: "
                    "rows would have to move between shards")
    return None


def _write_plan(tree: exp.Expression, n: int) -> Plan:
    if isinstance(tree, exp.Insert):
        schema = tree.this
        cols = [c.name for c in schema.expressions] if isinstance(schema, exp.Schema) else []
        values = tree.expression
        if SHARD_KEY in cols and isinstance(values, exp.Values):
            i = cols.index(SHARD_KEY)
            keys = _lit_ints([row.expressions[i] for row in values.expressions])
            if keys:
                shards = sorted({shard_of(k, n) for k in keys})
                if len(shards) == 1:
                    return Plan("direct", shards, tree.sql(dialect="postgres"),
                                reasons=[f"insert carries {SHARD_KEY}: shard {shards[0]}"],
                                executes=False)
                return Plan("blocked", shards, reasons=[
                    "rows belong to several shards; split the insert per shard"])
        return Plan("blocked", reasons=[f"insert without a literal {SHARD_KEY} cannot be routed"])
    shards = key_shards(tree.args.get("where"), n)
    if shards and len(shards) == 1:
        return Plan("direct", shards, tree.sql(dialect="postgres"),
                    reasons=[f"write filtered on {SHARD_KEY}: routed to shard {shards[0]}"],
                    executes=False)
    return Plan("blocked", reasons=[
        f"a write without a single {SHARD_KEY} would touch several shards; "
        "that needs a two-phase commit, which the router does not offer"])


def _scan_cols(tree: exp.Expression) -> list[str]:
    return sorted({c.name for c in tree.find_all(exp.Column)})


def plan(sql: str, n: int) -> Plan:
    try:
        tree = parse(sql)
    except sqlglot.errors.SqlglotError as exc:
        return Plan("blocked", reasons=[f"does not parse as Postgres SQL: {str(exc)[:120]}"])
    if isinstance(tree, exp.Insert | exp.Update | exp.Delete):
        unknown = _tables(tree) - KNOWN
        if unknown:
            return Plan("blocked", reasons=[f"unknown table {sorted(unknown)[0]}"])
        return _write_plan(tree, n)
    if not isinstance(tree, exp.Select):
        return Plan("blocked", reasons=["only SELECT, INSERT, UPDATE and DELETE are routed"])
    unknown = _tables(tree) - KNOWN
    if unknown:
        return Plan("blocked", reasons=[f"unknown table {sorted(unknown)[0]}"])
    odd = [type(x).__name__ for x in tree.find_all(exp.Window, exp.Subquery, exp.With, exp.Union)]
    if odd:
        return Plan("rewrite", reasons=[
            f"{sorted(set(odd))[0]} cannot be split into per-shard work by the planner"])
    bad_join = _joins_ok(tree)
    if bad_join:
        return Plan("rewrite", reasons=[bad_join])
    shards = key_shards(tree.args.get("where"), n)
    if shards and len(shards) == 1:
        return Plan("direct", shards, tree.sql(dialect="postgres"), reasons=[
            f"WHERE {SHARD_KEY} = const: one shard, SQL passes through unchanged"])
    targets = shards or list(range(n))
    why = (f"{SHARD_KEY} IN (...) hits {len(targets)} of {n} shards"
           if shards else f"no {SHARD_KEY} filter: all {n} shards")
    return _decompose(tree, targets, why)


def _decompose(sel: exp.Select, targets: list[int], why: str) -> Plan:
    aggs = list(sel.find_all(exp.AggFunc))
    group = sel.args.get("group")
    if not aggs and not group:
        return _decompose_rows(sel, targets, why)
    for a in aggs:
        if not isinstance(a, SUPPORTED_AGGS):
            return Plan("rewrite", reasons=[f"{a.key.upper()} has no partial form"])
        if a.this is not None and isinstance(a.this, exp.Distinct) and not isinstance(a, exp.Count):
            return Plan("rewrite", reasons=[f"{a.key.upper()}(DISTINCT ...) has no partial form"])
    gcols = group.expressions if group else []
    if not all(isinstance(g, exp.Column) for g in gcols):
        return Plan("rewrite", reasons=["GROUP BY an expression: the planner groups on columns"])

    gname = {g.name: f"g{i}" for i, g in enumerate(gcols)}
    partials: list[exp.Expression] = []
    seen: dict[str, str] = {}
    distinct_cols: list[exp.Expression] = []

    def partial(fn: exp.Expression, label: str) -> str:
        key = fn.sql()
        if key not in seen:
            seen[key] = f"p{len(seen)}"
            partials.append(exp.alias_(fn.copy(), seen[key]))
        return seen[key]

    def rewrite(node: exp.Expression) -> exp.Expression:
        if isinstance(node, exp.Column) and node.name in gname:
            return exp.column(gname[node.name])
        if isinstance(node, exp.Count) and isinstance(node.this, exp.Distinct):
            col = node.this.expressions[0]
            name = f"d{len(distinct_cols)}"
            distinct_cols.append(exp.alias_(col.copy(), name))
            return exp.Count(this=exp.Distinct(expressions=[exp.column(name)]))
        if isinstance(node, exp.Count):
            return exp.Sum(this=exp.column(partial(node, "c")))
        if isinstance(node, exp.Sum):
            return exp.Sum(this=exp.column(partial(node, "s")))
        if isinstance(node, exp.Min | exp.Max):
            return type(node)(this=exp.column(partial(node, "m")))
        if isinstance(node, exp.Avg):
            s = partial(exp.Sum(this=node.this.copy()), "s")
            c = partial(exp.Count(this=node.this.copy()), "c")
            one = exp.Literal.number("1.0")
            return exp.Div(this=exp.Mul(this=exp.Sum(this=exp.column(s)), expression=one),
                           expression=exp.Anonymous(this="NULLIF", expressions=[
                               exp.Sum(this=exp.column(c)), exp.Literal.number(0)]))
        return node

    def _top_down(e: exp.Expression) -> exp.Expression:
        if isinstance(e, exp.AggFunc | exp.Column):
            return rewrite(e)
        for k, v in list(e.args.items()):
            if isinstance(v, exp.Expression):
                e.set(k, _top_down(v))
            elif isinstance(v, list):
                e.set(k, [_top_down(x) if isinstance(x, exp.Expression) else x for x in v])
        return e

    items = []
    for i in sel.expressions:
        new = _top_down(i.copy())
        if isinstance(i, exp.Column) and i.name in gname:
            new = exp.alias_(new, i.name)
        items.append(new)
    having = sel.args.get("having")
    having_m = _top_down(having.copy()) if having else None
    order = sel.args.get("order")
    order_m = _top_down(order.copy()) if order else None

    scatter_items = [exp.alias_(g.copy(), gname[g.name]) for g in gcols] + distinct_cols + partials
    scatter = sel.copy()
    scatter.set("expressions", scatter_items)
    for k in ("having", "order", "limit", "offset", "distinct"):
        scatter.set(k, None)
    group_by = [g.copy() for g in gcols] + [d.this.copy() for d in distinct_cols]
    scatter.set("group", exp.Group(expressions=group_by) if group_by else None)

    merge = exp.select(*items).from_("partials")
    if gcols:
        merge = merge.group_by(*[exp.column(gname[g.name]) for g in gcols])
    if having_m is not None:
        merge.set("having", having_m)
    if order_m is not None:
        merge.set("order", order_m)
    for k in ("limit", "offset"):
        if sel.args.get(k) is not None:
            merge.set(k, sel.args[k].copy())
    return Plan("scatter", targets, scatter.sql(dialect="postgres"), merge.sql(dialect="postgres"),
                [why, "aggregates split into per-shard partials, combined at the router"])


def _decompose_rows(sel: exp.Select, targets: list[int], why: str) -> Plan:
    limit, offset = sel.args.get("limit"), sel.args.get("offset")
    lim = _lit_ints([limit.expression]) if limit else None
    off = _lit_ints([offset.expression]) if offset else [0]
    if (limit and not lim) or off is None:
        return Plan("rewrite", reasons=["LIMIT/OFFSET is not a literal"])
    out_names = {i.alias_or_name for i in sel.expressions}
    star = any(isinstance(i, exp.Star) for i in sel.expressions)
    order = sel.args.get("order")
    if order and not star:
        for o in order.expressions:
            col = o.this
            if not isinstance(col, exp.Column) or col.name not in out_names:
                return Plan("rewrite", reasons=["ORDER BY a column that is not selected"])
    scatter = sel.copy()
    scatter.set("offset", None)
    if lim:
        scatter.set("limit", exp.Limit(expression=exp.Literal.number(lim[0] + off[0])))
    merge = exp.select("*").from_("partials")
    if sel.args.get("distinct"):
        merge.set("distinct", exp.Distinct())
    if order:
        merge.set("order", order.transform(
            lambda n: exp.column(n.name) if isinstance(n, exp.Column) else n))
    for k in ("limit", "offset"):
        if sel.args.get(k) is not None:
            merge.set(k, sel.args[k].copy())
    return Plan("scatter", targets, scatter.sql(dialect="postgres"), merge.sql(dialect="postgres"),
                [why, "each shard returns its top rows; the router merges and applies LIMIT"])

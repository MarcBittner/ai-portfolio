"""Reads one SELECT and says which output columns a bad input column reaches, and on which days.

The syntax tree comes from DuckDB's own parser. Anything this module does not understand raises
Unreadable, and the planner then treats the whole model as bad.
"""

import json
import re
import threading
from calendar import monthrange
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

import duckdb

Span = tuple[date, date, str]  # first day, last day, bucket: day, week, month, quarter or year
DATE_PARTS = {"day", "days", "week", "month", "quarter", "year", "hour", "minute", "second", "dayofweek", "epoch"}
BUCKETS = ["day", "week", "month", "quarter", "year"]
RANKS = {"WINDOW_ROW_NUMBER", "WINDOW_RANK", "WINDOW_RANK_DENSE"}
WHOLE_PARTITION = {"WINDOW_NTILE", "WINDOW_PERCENT_RANK", "WINDOW_CUME_DIST"}
FOREVER = 100_000
MAX_SQL = 60_000


class Unreadable(Exception):
    pass


@dataclass(frozen=True)
class Col:
    bad: bool = False
    # Which days this column holds on the bad rows. None: cannot be told.
    span: Span | None = None


@dataclass
class Rel:
    cols: dict[str, Col] = field(default_factory=dict)
    row: bool = False  # rows may be missing, extra or repeated
    open: bool = False  # has columns that are not listed

    @property
    def tainted(self) -> bool:
        return self.row or any(c.bad for c in self.cols.values())


@dataclass
class Reading:
    rel: Rel
    lookback: int  # days of earlier input one output day needs
    notes: list[str]
    tables: list[tuple[str, ...]]


Lookup = Callable[[tuple[str, ...]], Rel | None]

_parser = duckdb.connect(config={"threads": 1, "memory_limit": "32MB", "enable_external_access": False})
_parser_lock = threading.Lock()


def parse(sql: str) -> dict:
    if len(sql) > MAX_SQL:
        raise Unreadable("the SQL is too long")
    bare = re.sub(r"'(?:[^']|'')*'|--[^\n]*|/\*.*?\*/", " ", sql, flags=re.DOTALL)
    # DuckDB reads Snowflake's payload:field as an alias, which would hide the real column.
    if re.search(r'[\w"\])]\s*:\s*(?!:)[A-Za-z_"]', bare.replace("::", " ")):
        raise Unreadable("it uses the payload:field path")
    with _parser_lock:
        text = _parser.execute("select json_serialize_sql(?)", [sql]).fetchone()[0]
    tree = json.loads(text)
    if tree.get("error"):
        raise Unreadable(tree.get("error_message", "it does not parse").split("\n")[0])
    if len(tree["statements"]) != 1:
        raise Unreadable("it is not a single SELECT")
    return tree["statements"][0]["node"]


def read_select(sql: str, lookup: Lookup, last_day: date, trees: dict[str, dict] | None = None) -> Reading:
    reader = _Reader(lookup, last_day)
    try:
        tree = (trees or {}).get(sql) or parse(sql)
        if trees is not None:
            trees[sql] = tree
        rel = reader.query(tree, {}, None)
    except RecursionError:
        raise Unreadable("it is nested too deeply") from None
    except (KeyError, TypeError, IndexError) as e:
        raise Unreadable(f"unexpected syntax near {e}") from None
    return Reading(rel, reader.lookback, list(dict.fromkeys(reader.notes)), reader.tables)


def floor_to(day: date, bucket: str) -> date:
    if day == date.min or bucket == "day":
        return day
    if bucket == "week":
        return day - timedelta(days=day.weekday())
    month = {"month": day.month, "quarter": (day.month - 1) // 3 * 3 + 1, "year": 1}[bucket]
    return day.replace(month=month, day=1)


def bucket_end(day: date, bucket: str) -> date:
    if bucket == "day":
        return day
    if bucket == "week":
        return day + timedelta(days=6)
    last = day.month + {"month": 0, "quarter": 2, "year": 11}[bucket]
    return date(day.year, last, monthrange(day.year, last)[1])


def _hull(a: Span | None, b: Span | None) -> Span | None:
    if a is None or b is None or a[2] != b[2]:
        return None
    return min(a[0], b[0]), max(a[1], b[1]), a[2]


@dataclass
class _Scope:
    rels: list[tuple[str, Rel]]
    parent: "_Scope | None"
    aliases: dict[str, dict] = field(default_factory=dict)
    busy: set[str] = field(default_factory=set)

    @property
    def row(self) -> bool:
        return any(r.row for _, r in self.rels)

    @property
    def tainted(self) -> bool:
        return any(r.tainted for _, r in self.rels)


class _Reader:
    def __init__(self, lookup: Lookup, last_day: date):
        self.lookup, self.last_day = lookup, last_day
        self.notes: list[str] = []
        self.tables: list[tuple[str, ...]] = []
        self.lookback = 0

    # --- queries -------------------------------------------------------------------------

    def query(self, node: dict, ctes: dict[str, Rel], outer: _Scope | None) -> Rel:
        ctes = dict(ctes)
        for entry in (node.get("cte_map") or {}).get("map", []):
            rel = self.query(entry["value"]["query_node"], ctes, outer)
            ctes[entry["key"].lower()] = self._rename(rel, entry["value"].get("aliases") or [])
        kind = node["type"]
        if kind == "SELECT_NODE":
            return self._select(node, ctes, outer)
        if kind == "SET_OPERATION_NODE":
            return self._set_operation(node, ctes, outer)
        raise Unreadable(f"it uses {kind.replace('_', ' ').lower()}")

    def _set_operation(self, node, ctes, outer) -> Rel:
        parts = [self.query(c, ctes, outer) for c in node["children"]]
        if any(p.open or len(p.cols) != len(parts[0].cols) for p in parts):
            raise Unreadable("it unions inputs whose columns are not known")
        tainted = [p for p in parts if p.tainted]
        cols = {}
        for i, name in enumerate(parts[0].cols):
            here = [list(p.cols.values())[i] for p in tainted]
            span = here[0].span if here else None
            for c in here[1:]:
                span = _hull(span, c.span)
            cols[name] = Col(any(c.bad for c in here), span)
        out = Rel(cols, any(p.row for p in parts))
        compares = node["setop_type"] != "UNION" or not node.get("setop_all")
        if compares and out.tainted:
            self.notes.append("compares whole rows, so a bad value changes which rows exist")
            self._all_bad(out)
        return out

    def _select(self, node, ctes, outer) -> Rel:
        if node.get("sample"):
            raise Unreadable("it samples rows")
        scope = _Scope(self._from(node["from_table"], ctes, outer), outer)
        for item in node["select_list"]:
            if item.get("alias"):
                scope.aliases.setdefault(item["alias"].lower(), item)
        rows = scope.row
        if node.get("where_clause") and self._bad(node["where_clause"], scope, ctes):
            rows = True
            self.notes.append(f"filters on {self._names(node['where_clause'], scope, ctes)}")

        groups = list(node.get("group_expressions") or [])
        for g in groups:
            if g["class"] == "CONSTANT" and g["literal"]["kind"] == "INTEGER":
                g = node["select_list"][int(g["literal"]["text"]) - 1]
            if self._bad(g, scope, ctes):
                rows = True
                self.notes.append(f"groups by {self._names(g, scope, ctes)}")
        if node.get("aggregate_handling") == "FORCE_AGGREGATES":
            for item in node["select_list"]:
                if item["class"] != "STAR" and not _has_aggregate(item) and self._bad(item, scope, ctes):
                    rows = True
                    self.notes.append(f"groups by {self._names(item, scope, ctes)}")
        self._windows([node["select_list"], node.get("qualify"), node.get("modifiers")], scope, ctes, rows)
        for clause in ("having", "qualify"):
            if node.get(clause) and self._bad(node[clause], scope, ctes):
                rows = True
                self.notes.append(f"keeps or drops rows by {self._names(node[clause], scope, ctes)}")

        out = Rel()
        for item in node["select_list"]:
            if item["class"] == "STAR":
                self._star(item, scope, out, ctes)
                continue
            name = item.get("alias") or self._default_name(item)
            col = self._expr(item, scope, ctes)
            key, n = name.lower(), 1
            while key in out.cols:
                n += 1
                key = f"{name.lower()}_{n}"
            out.cols[key] = col
        for m in node.get("modifiers") or []:
            if m["type"] == "DISTINCT_MODIFIER" and out.tainted:
                rows = True
                self.notes.append("removes repeated rows, so a bad value changes which rows stay")
                targets = m.get("distinct_on_targets") or []
                days = [d for t in targets if (d := self._find_day(t, scope)) and d[0].cols[d[1]].span[2] == "day"]
                if targets and not days:
                    out.cols = {k: replace(c, span=None) for k, c in out.cols.items()}
            if m["type"] in ("LIMIT_MODIFIER", "LIMIT_PERCENT_MODIFIER") and (out.tainted or rows or scope.tainted):
                rows = True
                out.cols = {k: replace(c, span=None) for k, c in out.cols.items()}
                self.notes.append("keeps only the first rows, so any row may change")
        out.row = rows
        if rows:
            self._all_bad(out)
        return out

    @staticmethod
    def _all_bad(rel: Rel) -> None:
        rel.row = True
        rel.cols = {k: replace(c, bad=True) for k, c in rel.cols.items()}

    def _star(self, item, scope, out: Rel, ctes) -> None:
        if item.get("columns") or item.get("expr"):
            raise Unreadable("it picks columns by pattern")
        only = (item.get("relation_name") or "").lower()
        skip = {str(x).lower() for x in item.get("exclude_list") or []}
        if item.get("qualified_exclude_list"):
            raise Unreadable("it excludes columns by table")
        swap = {e["key"].lower(): e["value"] for e in item.get("replace_list") or []}
        new = {e["key"]["column"].lower(): e["value"].lower() for e in item.get("rename_list") or []}
        found = False
        for alias, rel in scope.rels:
            if only and alias != only:
                continue
            found = True
            out.open = out.open or rel.open
            for name, col in rel.cols.items():
                if name not in skip:
                    out.cols.setdefault(new.get(name, name), self._expr(swap[name], scope, ctes) if name in swap else col)
        if not found:
            raise Unreadable(f"{only or 'star'} is not one of its tables")

    # --- tables and joins ----------------------------------------------------------------

    def _from(self, t: dict, ctes, outer) -> list[tuple[str, Rel]]:
        kind = t["type"]
        if t.get("sample"):
            raise Unreadable("it samples rows")
        if kind == "EMPTY":
            return []
        if kind == "BASE_TABLE":
            path = tuple(p.lower() for p in (t.get("catalog_name"), t.get("schema_name"), t["table_name"]) if p)
            if len(path) == 1 and path[0] in ctes:
                rel = ctes[path[0]]
            else:
                self.tables.append(path)
                rel = self.lookup(path) or Rel(open=True)
            rel = self._rename(rel, t.get("column_name_alias") or [])
            return [((t.get("alias") or t["table_name"]).lower(), rel)]
        if kind == "SUBQUERY":
            rel = self.query(t["subquery"]["node"], ctes, outer)
            return [((t.get("alias") or "").lower(), self._rename(rel, t.get("column_name_alias") or []))]
        if kind == "JOIN":
            return self._join(t, ctes, outer)
        if kind in ("TABLE_FUNCTION", "EXPRESSION_LIST"):
            if any(True for _ in _find(t, "COLUMN_REF")) or any(True for _ in _find(t, "SUBQUERY")):
                raise Unreadable("it expands rows with a table function")
            names = [str(n).lower() for n in t.get("column_name_alias") or []]
            return [((t.get("alias") or "").lower(), Rel({n: Col() for n in names}, open=not names))]
        raise Unreadable(f"it uses {kind.replace('_', ' ').lower()}")

    @staticmethod
    def _rename(rel: Rel, names: list[str]) -> Rel:
        cols = dict(rel.cols)
        if names:
            old = list(cols.items())
            if rel.open or len(names) > len(old):
                raise Unreadable("it renames columns that are not known")
            cols = {(names[i].lower() if i < len(names) else n): c for i, (n, c) in enumerate(old)}
        return Rel(cols, rel.row, rel.open)

    def _join(self, t, ctes, outer) -> list[tuple[str, Rel]]:
        if t.get("ref_type") not in ("REGULAR", "CROSS"):
            raise Unreadable(f"it uses a {str(t.get('ref_type')).lower()} join")
        left, right = self._from(t["left"], ctes, outer), self._from(t["right"], ctes, outer)
        lbad, rbad = any(r.tainted for _, r in left), any(r.tainted for _, r in right)
        both = left + right
        pairs = []
        condition = t.get("condition")
        for eq in _equalities(condition):
            a = self._locate(eq["left"], both)
            b = self._locate(eq["right"], both)
            if a and b:
                pairs.append((a, b) if any(a[0] is r for _, r in left) else (b, a))
        decides = condition is not None and self._bad(condition, _Scope(both, outer), ctes)
        for name in t.get("using_columns") or []:
            a, b = _named(left, name.lower()), _named(right, name.lower())
            if a and b:
                pairs.append((a, b))
                decides = decides or a[0].cols[a[1]].bad or b[0].cols[b[1]].bad

        if lbad or rbad:
            shared = {}
            for (ra, ca), (rb, cb) in pairs:
                sa, sb = ra.cols[ca].span, rb.cols[cb].span
                span = _hull(sa, sb) if lbad and rbad else sa if lbad else sb
                if span:
                    shared[(id(ra), ca)] = shared[(id(rb), cb)] = span
            for side, keeps in ((left, lbad and not rbad), (right, rbad and not lbad)):
                for _, rel in side:
                    for name, col in rel.cols.items():
                        span = shared.get((id(rel), name)) or (col.span if keeps else None)
                        rel.cols[name] = replace(col, span=span)
        if decides:
            self.notes.append("joins on the bad column")
            for _, rel in both:
                rel.row = True
        return left if t.get("join_type") in ("SEMI", "ANTI") else both

    @staticmethod
    def _locate(expr, rels) -> tuple[Rel, str] | None:
        while expr.get("class") == "CAST":
            expr = expr["child"]
        if expr.get("class") != "COLUMN_REF":
            return None
        path = [p.lower() for p in expr["column_names"]]
        if len(path) > 1:
            return next(((r, path[-1]) for a, r in rels if a == path[-2] and path[-1] in r.cols), None)
        return _named(rels, path[0])

    # --- expressions ---------------------------------------------------------------------

    def _bad(self, expr, scope, ctes) -> bool:
        return self._expr(expr, scope, ctes).bad

    def _names(self, expr, scope, ctes) -> str:
        found = [c["column_names"][-1] for c in _find(expr, "COLUMN_REF") if self._column(c, scope, ctes).bad]
        return ", ".join(dict.fromkeys(found)) or "a value made from the bad column"

    def _expr(self, e, scope: _Scope, ctes) -> Col:
        kind = e.get("class")
        if kind == "COLUMN_REF":
            return self._column(e, scope, ctes)
        if kind == "CAST":
            child = self._expr(e["child"], scope, ctes)
            to_day = str(e["type_expr"].get("type_name", "")).upper() in ("DATE", "TIMESTAMP", "TIMESTAMP_NTZ", "DATETIME")
            return child if to_day else Col(child.bad)
        if kind == "FUNCTION" and e["function_name"].lower() in ("date_trunc", "datetrunc"):
            return self._date_trunc(e, scope, ctes)
        if kind == "FUNCTION" and e["function_name"].lower() in ("date", "to_date") and len(e["arguments"]) == 1:
            return self._expr(e["arguments"][0]["expression"], scope, ctes)
        if kind == "SUBQUERY":
            rel = self.query(e["subquery"]["node"], ctes, scope)
            if rel.tainted:
                self.notes.append("compares every row with a subquery on the bad data")
                for _, r in scope.rels:
                    r.cols = {k: replace(c, span=None) for k, c in r.cols.items()}
            child = e.get("child")
            return Col(rel.tainted or bool(child and self._bad(child, scope, ctes)))
        if kind == "STAR":
            return Col(scope.row)
        bad = scope.row and kind in ("FUNCTION", "WINDOW") and _has_aggregate(e, deep=False)
        for child in _children(e):
            bad = self._expr(child, scope, ctes).bad or bad
        return Col(bad)

    def _column(self, e, scope: _Scope | None, ctes) -> Col:
        path = [p.lower() for p in e["column_names"]]
        level = scope
        while level is not None:
            if len(path) > 1:
                for i in range(len(path) - 1, 0, -1):
                    for alias, rel in level.rels:
                        if alias == path[i - 1]:
                            if path[i] in rel.cols:
                                col = rel.cols[path[i]]
                                return col if i == len(path) - 1 else Col(col.bad)
                            if rel.open:
                                return Col(rel.row)
            hits = [r.cols[path[0]] for _, r in level.rels if path[0] in r.cols]
            if hits:
                spans = {h.span for h in hits if h.span}
                span = spans.pop() if len(spans) == 1 else None
                return Col(any(h.bad for h in hits), span if len(path) == 1 else None)
            if len(path) == 1 and path[0] in level.aliases and path[0] not in level.busy:
                level.busy.add(path[0])
                try:
                    return self._expr(level.aliases[path[0]], level, ctes)
                finally:
                    level.busy.discard(path[0])
            if any(r.open for _, r in level.rels):
                return Col(level.row)
            level = level.parent
        if len(path) == 1 and path[0] in DATE_PARTS:
            return Col()
        raise Unreadable(f"column {'.'.join(path)} is not in its inputs")

    def _date_trunc(self, e, scope, ctes) -> Col:
        args = [a["expression"] for a in e["arguments"]]
        unit = args[0].get("literal", {}).get("text") or (args[0].get("column_names") or [""])[-1]
        col = self._expr(args[1], scope, ctes)
        unit = str(unit).lower()
        if col.span is None or unit in ("hour", "minute", "second"):
            return col
        # A week does not nest in a month, so only day-level spans are rounded into weeks.
        nests = unit in BUCKETS and BUCKETS.index(unit) >= BUCKETS.index(col.span[2]) and (col.span[2] != "week" or unit == "week")
        if not nests:
            return Col(col.bad)
        lo, hi, _ = col.span
        self.notes.append(f"adds up by {unit}, so the whole {unit} is rebuilt")
        return Col(col.bad, (floor_to(lo, unit), floor_to(hi, unit), unit))

    @staticmethod
    def _default_name(item) -> str:
        if item["class"] == "COLUMN_REF":
            return item["column_names"][-1]
        while item["class"] == "CAST":
            item = item["child"]
            if item["class"] == "COLUMN_REF":
                return item["column_names"][-1]
        return item.get("function_name") or "column"

    # --- windows -------------------------------------------------------------------------

    def _windows(self, clauses, scope: _Scope, ctes, rows: bool) -> None:
        moved: dict[tuple[int, str], list[Span | None]] = {}
        lost = False
        for w in _find([c for c in clauses if c], "WINDOW"):
            before, after = _frame(w)
            by_day = any((c := self._find_day(p, scope)) and c[0].cols[c[1]].span[2] == "day" for p in w["partitions"])
            if w["type"] in RANKS:
                if not by_day:
                    self.notes.append("ranks rows: assumes copies of one row arrive on the same side of the landing limit")
            elif not by_day:
                self.lookback = max(self.lookback, min(before, FOREVER))
            inputs = [a["expression"] for a in w["arguments"]] + w["partitions"] + [o["expression"] for o in w["orders"]]
            inputs += [x for x in (w.get("filter_expr"),) if x]
            if by_day or not (rows or any(self._bad(x, scope, ctes) for x in inputs)):
                continue
            day = self._find_day(w["orders"][0]["expression"], scope) if len(w["orders"]) == 1 else None
            if day is None:
                lost = True
                self.notes.append("a window without a date order spreads the bad rows to any day")
                continue
            rel, name = day
            lo, hi, bucket = rel.cols[name].span
            hi = self.last_day if before >= FOREVER else min(hi + timedelta(days=before), max(self.last_day, hi))
            lo = date.min if after >= FOREVER else lo - timedelta(days=after)
            moved.setdefault((id(rel), name), []).append((floor_to(lo, bucket), floor_to(hi, bucket), bucket))
            if 0 < before < FOREVER:
                self.notes.append(f"a {before + 1}-day window: a bad day is still in the sum {before} days later")
            elif before >= FOREVER:
                self.notes.append("a running or row-counted window: every later day is suspect")
        if not moved and not lost:
            return
        for _, rel in scope.rels:
            for name, col in rel.cols.items():
                spans = moved.get((id(rel), name))
                span = None
                if spans and len(moved) == 1 and not lost:
                    span = col.span
                    for s in spans:
                        span = _hull(span, s)
                rel.cols[name] = replace(col, span=span)

    def _find_day(self, expr, scope) -> tuple[Rel, str] | None:
        found = self._locate(expr, scope.rels)
        return found if found and found[0].cols[found[1]].span else None


def _frame(w) -> tuple[int, int]:
    """How many days forward a bad row reaches, and how many backwards."""
    if w["type"] in WHOLE_PARTITION or (not w["orders"] and w["type"] not in RANKS):
        return FOREVER, FOREVER
    if w["type"] == "WINDOW_LAG":
        before, after = FOREVER, 0
    elif w["type"] == "WINDOW_LEAD":
        before, after = 0, FOREVER
    else:
        before = _bound(w["start"], w.get("start_expr"), "PRECEDING")
        after = _bound(w["end"], w.get("end_expr"), "FOLLOWING")
    if w["orders"] and w["orders"][0]["type"] == "DESCENDING":
        before, after = after, before
    return before, after


def _bound(kind: str, expr, direction: str) -> int:
    if kind.startswith("CURRENT_ROW"):
        return 0
    if kind == f"EXPR_{direction}_RANGE":
        return _interval_days(expr)
    return FOREVER


def _interval_days(expr) -> int:
    numbers = [c["literal"] for c in _find(expr, "CONSTANT")]
    names = [f["function_name"].lower() for f in _find(expr, "FUNCTION")]
    text = " ".join(str(n["text"]) for n in numbers)
    unit = next((n[3:] for n in names if n.startswith("to_")), None) or next(iter(re.findall(r"[a-z]+", text.lower())), "days")
    amount = re.search(r"\d+", text)
    per = {"day": 1, "week": 7, "month": 31, "quarter": 92, "year": 366, "hour": 1 / 24, "minute": 1 / 1440}.get(unit.rstrip("s"))
    if not amount or per is None or any(n not in ("trunc",) and not n.startswith("to_") for n in names):
        return FOREVER
    return int(-(-int(amount.group()) * per // 1))


def _children(e):
    for value in e.values() if isinstance(e, dict) else e:
        if isinstance(value, dict):
            if "class" in value:
                yield value
            else:
                yield from _children(value)
        elif isinstance(value, list):
            yield from _children([v for v in value if isinstance(v, dict)]) if all("class" not in v for v in value if isinstance(v, dict)) \
                else (v for v in value if isinstance(v, dict) and "class" in v)


def _find(e, kind: str):
    """Expressions of one class, not looking inside subqueries."""
    if isinstance(e, list):
        for x in e:
            yield from _find(x, kind)
    elif isinstance(e, dict):
        if e.get("class") == kind:
            yield e
        if e.get("class") != "SUBQUERY":
            for x in e.values():
                if isinstance(x, (dict, list)):
                    yield from _find(x, kind)


_AGGREGATES = {
    "count", "count_star", "sum", "avg", "mean", "min", "max", "median", "mode", "stddev", "stddev_samp", "stddev_pop", "variance",
    "var_samp", "var_pop", "any_value", "first", "last", "arbitrary", "string_agg", "listagg", "group_concat", "array_agg", "list",
    "approx_count_distinct", "count_if", "bool_and", "bool_or", "quantile_cont", "quantile_disc", "percentile_cont", "percentile_disc",
    "arg_max", "arg_min", "max_by", "min_by", "sum_no_overflow", "product", "corr", "approx_quantile", "histogram", "booland_agg", "boolor_agg",
}


def _has_aggregate(e, deep: bool = True) -> bool:
    if not deep:
        return e["class"] == "WINDOW" or e["function_name"].lower() in _AGGREGATES
    return any(f["function_name"].lower() in _AGGREGATES for f in _find(e, "FUNCTION"))


def _equalities(e):
    if not e:
        return
    if e.get("class") == "CONJUNCTION" and e.get("type") == "CONJUNCTION_AND":
        for c in e["children"]:
            yield from _equalities(c)
    elif e.get("class") == "COMPARISON" and e.get("type") == "COMPARE_EQUAL":
        yield e


def _named(rels, name: str) -> tuple[Rel, str] | None:
    hits = [(r, name) for _, r in rels if name in r.cols]
    return hits[0] if len(hits) == 1 else None

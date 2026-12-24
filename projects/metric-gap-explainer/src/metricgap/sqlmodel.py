"""Reads a report's SQL into named parts that can be compared and exchanged between two reports.

DuckDB parses. Aliases, column order, layout and the names of CTEs are normalised away first, so that what is
left to compare is meaning: which rows, which dates, which joins, which sums.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

LONGEST = 20_000


class Unsupported(ValueError):
    """The query cannot be compared here. The message is written for the person who pasted it."""


@dataclass
class Join:
    relation: str
    kind: str
    on: tuple[str, ...]


@dataclass
class Node:
    """One SELECT. Relations go by their table or CTE name; conditions are canonical SQL text."""

    base: str
    joins: list[Join] = field(default_factory=list)
    where: dict[str, tuple[str, ...]] = field(default_factory=dict)
    select: dict[str, str] = field(default_factory=dict)
    group: tuple[str, ...] = ()

    @property
    def relations(self) -> list[str]:
        return [self.base, *(j.relation for j in self.joins)]


@dataclass
class Query:
    ctes: dict[str, Node]
    main: Node
    value: str

    def nodes(self):
        yield from self.ctes.items()
        yield "main", self.main

    def node(self, name: str) -> Node:
        return self.main if name == "main" else self.ctes[name]

    def clone(self) -> Query:
        return copy.deepcopy(self)


def parse(sql: str, engine) -> Query:
    if not sql or not sql.strip():
        raise Unsupported("Paste a query first.")
    if len(sql) > LONGEST:
        raise Unsupported(f"The query is longer than {LONGEST:,} characters.")
    tree = engine.parse_tree(sql)
    if tree.get("error"):
        if tree.get("error_type") == "not implemented":
            raise Unsupported("Only a SELECT can be compared.")
        raise Unsupported(f"This is not valid SQL: {tree.get('error_message', '')[:200]}")
    if len(tree["statements"]) != 1:
        raise Unsupported("Paste one query at a time." if tree["statements"] else "Paste a query first.")
    return _Reader(engine).query(tree["statements"][0]["node"])


class _Reader:
    def __init__(self, engine):
        self.engine = engine
        self.ctes: dict[str, Node] = {}

    def query(self, tree: dict) -> Query:
        main = self.node(tree)
        names = list(main.select)
        if len(names) != 2 or names[0] != "plan_id":
            raise Unsupported("The report must return plan_id and one number, in that order.")
        value = names[1]
        if main.group != (main.select["plan_id"],):
            raise Unsupported("The report must be grouped by plan_id and nothing else.")
        main.select = {"plan_id": main.select["plan_id"], "value": main.select[value]}
        return Query(self.ctes, main, value)

    def node(self, t: dict) -> Node:
        self._refuse_extras(t)
        for entry in t["cte_map"]["map"]:
            self._add_cte(entry["key"].lower(), entry["value"]["query_node"])
        joins: list[tuple[str, str, object]] = []
        scope: dict[str, str] = {}
        base = self._from(t["from_table"], scope, joins)
        node = Node(base)
        read = [base]
        for relation, kind, condition in joins:
            node.joins.append(Join(relation, kind, self._on(condition, relation, read, scope)))
            read.append(relation)
        for i, item in enumerate(t["select_list"]):
            if item["class"] == "STAR":
                raise Unsupported("Name the columns instead of *.")
            name = (item["alias"] or (item["column_names"][-1] if item["class"] == "COLUMN_REF" else f"column{i + 1}")).lower()
            if name in node.select:
                raise Unsupported(f"The column name {name} is used twice.")
            node.select[name] = self.text(item, scope)
        node.group = tuple(sorted(self._group(g, node, scope) for g in t["group_expressions"]))
        for condition in self.conjuncts(t["where_clause"], scope):
            node.where.setdefault(self._topic(condition), []).append(condition[0])
        node.where = {k: tuple(sorted(v)) for k, v in sorted(node.where.items())}
        return node

    def _refuse_extras(self, t: dict) -> None:
        if t["type"] != "SELECT_NODE":
            raise Unsupported("UNION and other set operations cannot be compared here.")
        for m in t["modifiers"]:
            if m["type"] != "ORDER_MODIFIER":
                raise Unsupported("LIMIT and DISTINCT change which rows count, so they cannot be compared here.")
        for part in ("having", "qualify", "sample"):
            if t.get(part):
                raise Unsupported(f"{part.upper()} cannot be compared here.")
        if len(t["group_sets"]) > 1 or t["aggregate_handling"] != "STANDARD_HANDLING":
            raise Unsupported("Grouping sets and GROUP BY ALL cannot be compared here. Name the columns.")

    def _add_cte(self, name: str, tree: dict) -> None:
        if name in self.ctes or name in self.engine.schema:
            raise Unsupported(f"The name {name} is used for two different things.")
        self.ctes[name] = self.node(tree)

    def _from(self, t: dict, scope: dict, joins: list) -> str:
        if t["type"] == "JOIN":
            if t.get("ref_type", "REGULAR") != "REGULAR" or t["join_type"] not in ("INNER", "LEFT"):
                raise Unsupported("Only INNER and LEFT joins on a condition can be compared here.")
            if t["right"]["type"] == "JOIN":
                raise Unsupported("Joins inside brackets cannot be compared here. Write them one after the other.")
            base = self._from(t["left"], scope, joins)
            relation = self._from(t["right"], scope, joins)
            joins.append((relation, t["join_type"], t["condition"] or t.get("using_columns")))
            return base
        if t["type"] == "SUBQUERY":
            name = t["alias"].lower()
            if not name:
                raise Unsupported("Give the query in FROM a name.")
            self._add_cte(name, t["subquery"]["node"])
        elif t["type"] == "BASE_TABLE":
            name = t["table_name"].lower()
            place = t["schema_name"].lower()
            if place == "" and name in self.ctes:
                pass
            elif name not in self.engine.schema or place not in ("", "silver"):
                raise Unsupported(f"There is no table {place + '.' if place else ''}{name}. "
                                  f"This desk has {', '.join('silver.' + n for n in self.engine.schema)}.")
        elif t["type"] == "EMPTY":
            raise Unsupported("The report must read at least one table.")
        else:
            raise Unsupported("A report here only reads the tables it is given, joined with INNER or LEFT.")
        if name in scope.values():
            raise Unsupported(f"{name} is read twice in one SELECT, which cannot be compared here.")
        scope[(t["alias"] or name).lower()] = name
        return name

    def _on(self, condition, relation: str, read: list[str], scope: dict) -> tuple[str, ...]:
        if isinstance(condition, list):
            out = []
            for column in (c.lower() for c in condition):
                left = next((r for r in read if column in self.columns(r)), None)
                if left is None or column not in self.columns(relation):
                    raise Unsupported(f"USING ({column}): the column is not on both sides.")
                out.append(" = ".join(sorted((f"{left}.{column}", f"{relation}.{column}"))))
            return tuple(sorted(out))
        if not condition:
            raise Unsupported("Every join needs a condition.")
        return tuple(sorted(c[0] for c in self.conjuncts(condition, scope)))

    def _group(self, g: dict, node: Node, scope: dict) -> str:
        if g["class"] == "CONSTANT" and g["literal"]["kind"] == "INTEGER":
            position = int(g["literal"]["text"])
            if not 1 <= position <= len(node.select):
                raise Unsupported(f"GROUP BY {position}: there is no such column.")
            return list(node.select.values())[position - 1]
        if g["class"] == "COLUMN_REF" and len(g["column_names"]) == 1:
            name = g["column_names"][0].lower()
            if name in node.select and not any(name in self.columns(r) for r in scope.values()):
                return node.select[name]
        return self.text(g, scope)

    # ---- expressions

    def columns(self, relation: str) -> dict[str, str]:
        if relation in self.ctes:
            return {c: "?" for c in self.ctes[relation].select}
        return self.engine.schema[relation]

    def conjuncts(self, tree, scope: dict) -> list[tuple[str, frozenset[str]]]:
        """The AND-ed conditions, each as canonical text with the columns it uses."""
        if not tree:
            return []
        if tree["type"] == "CONJUNCTION_AND":
            return [c for child in tree["children"] for c in self.conjuncts(child, scope)]
        if tree["type"] == "COMPARE_BETWEEN":
            low = _compare("COMPARE_GREATERTHANOREQUALTO", tree["input"], tree["lower"])
            high = _compare("COMPARE_LESSTHANOREQUALTO", tree["input"], tree["upper"])
            return self.conjuncts(low, scope) + self.conjuncts(high, scope)
        used: set[str] = set()
        text = self.text(_turn(tree), scope, used)
        if tree["type"] == "CONJUNCTION_OR":
            text = f"({text})"
        if len(used) == 1:
            relation, column = next(iter(used)).split(".")
            if self.columns(relation).get(column) == "DATE":
                text = _whole_days(text)
        return [(text, frozenset(used))]

    def text(self, tree: dict, scope: dict, used: set[str] | None = None) -> str:
        t = copy.deepcopy(tree)
        self._resolve(t, scope, used if used is not None else set())
        t["alias"] = ""
        return self.engine.render(t)

    def _resolve(self, t, scope: dict, used: set[str]) -> None:
        if isinstance(t, list):
            for item in t:
                self._resolve(item, scope, used)
            return
        if not isinstance(t, dict):
            return
        kind = t.get("class")
        if kind == "SUBQUERY":
            raise Unsupported("A query inside an expression cannot be compared here. Move it to a CTE.")
        if kind == "WINDOW":
            raise Unsupported("A window function cannot be compared here.")
        if kind in ("PARAMETER", "LAMBDA", "POSITIONAL_REFERENCE"):
            raise Unsupported("Parameters and lambdas cannot be compared here.")
        if kind == "FUNCTION":
            t["function_name"] = t["function_name"].lower()
        if kind == "COLUMN_REF":
            t["column_names"] = self._column([n.lower() for n in t["column_names"]], scope)
            used.add(".".join(t["column_names"]))
            return
        for value in list(t.values()):
            self._resolve(value, scope, used)

    def _column(self, names: list[str], scope: dict) -> list[str]:
        if names[0] == "silver":
            names = names[1:]
        if len(names) == 2:
            relation = scope.get(names[0])
            if relation is None:
                raise Unsupported(f"{names[0]}.{names[1]}: nothing here is called {names[0]}.")
            if names[1] not in self.columns(relation):
                raise Unsupported(f"{relation} has no column {names[1]}.")
            return [relation, names[1]]
        found = [r for r in scope.values() if names[-1] in self.columns(r)]
        if len(names) != 1 or not found:
            raise Unsupported(f"No table in this query has a column {'.'.join(names)}.")
        if len(found) > 1:
            raise Unsupported(f"{names[0]} is in {' and '.join(found)}. Say which one.")
        return [found[0], names[0]]

    def _topic(self, condition: tuple[str, frozenset[str]]) -> str:
        """Conditions that answer the same question belong together: all dates of one table are one time window."""
        columns = sorted(condition[1])
        if columns and all(self.columns(r).get(c) == "DATE" for r, c in (x.split(".") for x in columns)):
            return "period"
        return "+".join(dict.fromkeys(c.split(".")[1] for c in columns)) or "constant"


FLIP = {"COMPARE_LESSTHAN": "COMPARE_GREATERTHAN", "COMPARE_GREATERTHAN": "COMPARE_LESSTHAN",
        "COMPARE_LESSTHANOREQUALTO": "COMPARE_GREATERTHANOREQUALTO",
        "COMPARE_GREATERTHANOREQUALTO": "COMPARE_LESSTHANOREQUALTO",
        "COMPARE_EQUAL": "COMPARE_EQUAL", "COMPARE_NOTEQUAL": "COMPARE_NOTEQUAL"}


def _whole_days(text: str) -> str:
    """On a DATE column "< 1 April" and "<= 31 March" are one condition. Timestamps never get here."""
    m = re.fullmatch(r"(\w+\.\S+) ([<>]) CAST\('(\d{4}-\d\d-\d\d)' AS DATE\)", text)
    if not m:
        return text
    day = date.fromisoformat(m[3]) + timedelta(days=1 if m[2] == ">" else -1)
    return f"{m[1]} {m[2]}= CAST('{day}' AS DATE)"


def _compare(kind: str, left: dict, right: dict) -> dict:
    return {"class": "COMPARISON", "type": kind, "alias": "", "left": left, "right": right}


def _turn(t: dict) -> dict:
    """One spelling for one meaning: column on the left, columns in a fixed order, IN lists sorted, IN of one as =."""
    if t["class"] == "COMPARISON" and t["type"] in FLIP:
        left, right = t["left"], t["right"]
        columns = left["class"] == right["class"] == "COLUMN_REF"
        if (columns and left["column_names"] > right["column_names"]) or (
                right["class"] == "COLUMN_REF" and left["class"] != "COLUMN_REF"):
            return _compare(FLIP[t["type"]], right, left)
    if t["type"] in ("COMPARE_IN", "COMPARE_NOT_IN") and all(c["class"] == "CONSTANT" for c in t["children"][1:]):
        values = {json.dumps(c["literal"], sort_keys=True): c for c in t["children"][1:]}
        if len(values) == 1:
            return _compare("COMPARE_EQUAL" if t["type"] == "COMPARE_IN" else "COMPARE_NOTEQUAL", *t["children"][:2])
        return {**t, "children": [t["children"][0], *(values[k] for k in sorted(values))]}
    return t


# ---- one set of names for two queries


def align(query: Query, reference: Query) -> Query:
    """Gives CTEs and their columns the names the reference uses, where they stand for the same thing."""
    names = {}
    free = [n for n in reference.ctes if n not in query.ctes]
    for name, node in query.ctes.items():
        if name in reference.ctes:
            continue
        twin = next((f for f in free if set(reference.ctes[f].relations) == set(node.relations)), None)
        if twin:
            free.remove(twin)
            names[name] = twin
    out = _rename_ctes(query, names)
    for name, node in out.ctes.items():
        if name not in reference.ctes:
            continue
        theirs = reference.ctes[name].select
        columns = {}
        left = [c for c in theirs if c not in node.select]
        for column in [c for c in node.select if c not in theirs]:
            same = next((c for c in left if theirs[c] == node.select[column]), left[0] if len(left) == 1 else None)
            if same:
                left.remove(same)
                columns[column] = same
        if columns:
            node.select = {columns.get(c, c): e for c, e in node.select.items()}
            _rewrite(out, name, lambda t, r=name, m=columns: re.sub(
                rf"\b{r}\.(\w+)", lambda x: f"{r}.{m.get(x[1], x[1])}", t))
    return out


def _rename_ctes(query: Query, names: dict[str, str]) -> Query:
    out = query.clone()
    if not names:
        return out
    pattern = re.compile(r"\b(" + "|".join(map(re.escape, names)) + r")\.")
    _rewrite(out, None, lambda t: pattern.sub(lambda m: names[m[1]] + ".", t))
    for _, node in out.nodes():
        node.base = names.get(node.base, node.base)
        for j in node.joins:
            j.relation = names.get(j.relation, j.relation)
    out.ctes = {names.get(n, n): node for n, node in out.ctes.items()}
    return out


def _rewrite(query: Query, relation: str | None, change) -> None:
    for _, node in query.nodes():
        if relation and relation not in node.relations:
            continue
        node.where = {k: tuple(sorted(_sides(change(c)) for c in v)) for k, v in node.where.items()}
        node.select = {k: change(v) for k, v in node.select.items()}
        node.group = tuple(sorted(change(g) for g in node.group))
        for j in node.joins:
            j.on = tuple(sorted(_sides(change(c)) for c in j.on))


def _sides(condition: str) -> str:
    m = re.fullmatch(r"(\w+\.\w+) = (\w+\.\w+)", condition)
    return " = ".join(sorted(m.groups())) if m else condition


# ---- back to SQL


def render(q: Query, source=lambda table: f"silver.{table}", total: bool = False) -> str:
    """The query as text. With total, the same number over all plans together."""
    parts = []
    for name, node in q.ctes.items():
        body = render_node(node, q, source).replace("\n", "\n    ")
        parts.append(f"{name} AS (\n    {body}\n)")
    main = q.main
    if total:
        main = Node(main.base, main.joins, main.where, {"value": main.select["value"]}, ())
    return ("WITH " + ", ".join(parts) + "\n" if parts else "") + render_node(main, q, source)


def render_node(n: Node, q: Query, source=lambda table: f"silver.{table}") -> str:
    def name(r):
        return r if r in q.ctes else f"{source(r)} AS {r}"

    columns = ", ".join(e if e == f"{e.split('.')[0]}.{c}" else f"{e} AS {c}" for c, e in n.select.items())
    lines = [f"SELECT {columns}", f"FROM {name(n.base)}"]
    lines += [f"{j.kind} JOIN {name(j.relation)}\n    ON {' AND '.join(j.on)}" for j in n.joins]
    where = [c for v in n.where.values() for c in v]
    if where:
        lines.append("WHERE " + "\n    AND ".join(where))
    if n.group:
        lines.append("GROUP BY " + ", ".join(n.group))
    return "\n".join(lines)

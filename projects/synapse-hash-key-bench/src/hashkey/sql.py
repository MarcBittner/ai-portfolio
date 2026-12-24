"""Reads one workload query with DuckDB's own parser and refuses what the planner cannot cost."""
from __future__ import annotations

import json
import re

import duckdb

from .model import Edge, Query, ReaderError
from .sample import TABLES

TOTALS = {"sum", "count", "count_star", "min", "max", "avg"}
FUNCTIONS = TOTALS | set("+ - * / % ~~ !~~ || abs round floor ceil coalesce lower upper trim left right substring length year month day quarter".split())
MAX_TABLES = 5


def _walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def _plain(sql: str) -> str:
    """The parts of T-SQL that only spell things differently."""
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"\[(\w+)\]", r"\1", sql)
    sql = re.sub(r"\bCOUNT_BIG\s*\(", "COUNT(", sql, flags=re.I)
    sql = re.sub(r"\bSELECT\s+TOP\s*\(?\s*\d+\s*\)?", "SELECT ", sql, flags=re.I)
    return sql.strip().rstrip(";").strip()


def read_query(con: duckdb.DuckDBPyConnection, name: str, runs: int, sql: str) -> Query:
    def refuse(text: str):
        return ReaderError(f"{name}: {text}")

    text = _plain(sql)
    if not text:
        raise refuse("write a SELECT.")
    if len(text) > 4000:
        raise refuse("longer than 4,000 characters.")
    if not text.isascii():
        raise refuse("use plain ASCII letters in the SQL.")
    tree = json.loads(con.execute("SELECT json_serialize_sql(?)", [text]).fetchone()[0])
    if tree["error"]:
        only = "only one SELECT can be read here." if "Only SELECT" in tree["error_message"] else tree["error_message"]
        raise refuse(only)
    if len(tree["statements"]) != 1:
        raise refuse("write one SELECT.")
    node = tree["statements"][0]["node"]
    if node["type"] != "SELECT_NODE" or node["cte_map"]["map"]:
        raise refuse("UNION and WITH are not read. Give the largest SELECT on its own.")
    q = Query(name, runs, sql)

    joins: list[tuple[dict, int | None]] = []

    def visit(ref: dict) -> None:
        if ref["type"] == "BASE_TABLE":
            table = ref["table_name"].lower()
            if table not in TABLES:
                raise refuse(f"the table {ref['table_name']} is not in this warehouse.")
            q.tables.append(table)
            q.aliases.append((ref["alias"] or table).lower())
            q.used.append(set())
        elif ref["type"] == "JOIN":
            if ref["join_type"] not in ("INNER", "LEFT") or ref["ref_type"] != "REGULAR" or ref["using_columns"]:
                raise refuse("only JOIN ... ON and LEFT JOIN ... ON are read.")
            visit(ref["left"])
            if ref["right"]["type"] != "BASE_TABLE":
                raise refuse("join tables one after the other, without brackets.")
            visit(ref["right"])
            joins.append((ref["condition"], len(q.tables) - 1 if ref["join_type"] == "LEFT" else None))
        else:
            raise refuse("a query inside FROM is not read.")

    if node["from_table"]["type"] == "EMPTY":
        raise refuse("there is no FROM.")
    visit(node["from_table"])
    if len(q.tables) > MAX_TABLES:
        raise refuse(f"at most {MAX_TABLES} tables in one query.")
    if len(set(q.aliases)) < len(q.aliases):
        raise refuse("two tables have the same alias.")
    if len(set(q.tables)) < len(q.tables):
        raise refuse("a table joined to itself is not read.")

    output = {c.get("alias", "").lower() for c in node["select_list"]} - {""}

    def resolve(ref: dict) -> tuple[int, str]:
        *path, column = (part.lower() for part in ref["column_names"])
        owners = [i for i, t in enumerate(q.tables) if TABLES[t].column(column) and (not path or path[-1] in (q.aliases[i], t))]
        if len(owners) != 1:
            raise refuse(f"the column {'.'.join(ref['column_names'])} is {'in more than one table' if owners else 'not in these tables'}.")
        q.used[owners[0]].add(column)
        return owners[0], column

    def inspect(expression, output_names: bool = False) -> int:
        """Checks an expression, notes the columns it reads and returns its tables as a bit mask."""
        mask = 0
        for n in _walk(expression):
            kind = n.get("class")
            if kind in ("SUBQUERY", "WINDOW", "LAMBDA"):
                raise refuse("subqueries and window functions are not read.")
            if kind == "FUNCTION" and n["function_name"].lower() not in FUNCTIONS:
                raise refuse(f"the function {n['function_name']} is not read.")
            if kind == "COLUMN_REF":
                if output_names and len(n["column_names"]) == 1 and n["column_names"][0].lower() in output:
                    continue
                mask |= 1 << resolve(n)[0]
        return mask

    def source(n: dict) -> str:
        """The text of a condition, with column names that the working tables have."""
        start, length = n["query_location"], n["query_location_length"]
        refs = sorted((r for r in _walk(n) if r.get("class") == "COLUMN_REF"), key=lambda r: -r["query_location"])
        part = text[start:start + length]
        for r in refs:
            i, column = resolve(r)
            at = r["query_location"] - start
            part = f"{part[:at]}t{i}_{column}{part[at + r['query_location_length']:]}"
        return part

    def conjuncts(n: dict | None) -> list[dict]:
        if not n:
            return []
        if n["type"] == "CONJUNCTION_AND":
            return [c for child in n["children"] for c in conjuncts(child)]
        return [n]

    for condition, optional in joins:
        needs = 0
        found = False
        for c in conjuncts(condition):
            mask = inspect(c)
            sides = [c.get("left") or {}, c.get("right") or {}]
            if c["type"] == "COMPARE_EQUAL" and all(s.get("class") == "COLUMN_REF" for s in sides):
                (i, a), (j, b) = (resolve(s) for s in sides)
                if i != j:
                    q.edges.append(Edge(i, j, a, b))
                    needs |= mask
                    found = True
                    continue
            if optional is not None:
                raise refuse("in the ON of a LEFT JOIN only column = column is read.")
            q.filters.append((mask, source(c)))
        if not found:
            raise refuse("each JOIN needs an ON with column = column between two tables.")
        if optional is not None:
            q.outer[optional] = needs & ~(1 << optional)
    for c in conjuncts(node["where_clause"]):
        q.filters.append((inspect(c), source(c)))

    for item in node["select_list"]:
        if item["class"] == "STAR":
            raise refuse("name the columns instead of *. A columnstore reads only the columns you name.")
        inspect(item)
    inspect(node["having"], True)
    for m in node["modifiers"]:
        inspect(m.get("orders"), True)
    for g in node["group_expressions"]:
        if g["class"] == "CONSTANT":
            raise refuse("write column names in GROUP BY.")
        inspect(g)
        q.groups += [resolve(r) for r in _walk(g) if r.get("class") == "COLUMN_REF"]
    calls = [n for n in _walk(node["select_list"]) if n.get("class") == "FUNCTION" and n["function_name"].lower() in TOTALS]
    q.aggregates = bool(calls or node["group_expressions"])
    q.distinct = [resolve(r) for n in calls if n["distinct"] for r in _walk(n["arguments"]) if r.get("class") == "COLUMN_REF"]
    if any(m["type"] == "DISTINCT_MODIFIER" for m in node["modifiers"]):
        raise refuse("write GROUP BY instead of SELECT DISTINCT.")
    return q

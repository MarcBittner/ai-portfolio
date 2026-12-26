"""Reads and writes the test part of a dbt-style schema.yml."""
import re

import yaml

from .checks import CHANGE, COMBO, KINDS, LENGTH, PROPORTION, RANGE, RECENCY, TOTAL, Test, Wrong

LIMIT = 40_000
SHORT = {k.split(".")[-1]: k for k in KINDS}


class _Loader(yaml.SafeLoader):
    """Repeated references can make a small file grow without end, so they are refused."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise Wrong("References with * are not read here. Write the tests out.")
        return super().compose_node(parent, index)


def load(text: str) -> dict:
    if len(text) > LIMIT:
        raise Wrong("The test file is larger than 40,000 characters.")
    try:
        data = yaml.load(text, Loader=_Loader)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise Wrong(f"The test file is not valid YAML{f' near line {mark.line + 1}' if mark else ''}.") from None
    except RecursionError:
        raise Wrong("The test file is nested too deeply.") from None
    except ValueError as e:
        raise e if isinstance(e, Wrong) else Wrong("The test file holds a value that cannot be read, such as a date that does not exist.") from None
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise Wrong("The test file must begin with sources: or models:.")
    return data


def _items(node, what: str) -> list:
    if node is None:
        return []
    if not isinstance(node, list):
        raise Wrong(f"{what} must be a list, each entry with a dash in front.")
    return node


def _tables(data: dict):
    for source in _items(data.get("sources"), "sources"):
        if not isinstance(source, dict):
            raise Wrong("Each source needs a name and its tables.")
        yield from (_named(t, "table") for t in _items(source.get("tables"), "tables"))
    yield from (_named(m, "model") for m in _items(data.get("models"), "models"))


def _named(node, what: str) -> dict:
    if not isinstance(node, dict) or not isinstance(node.get("name"), str):
        raise Wrong(f"Each {what} needs a name.")
    return node


def _tests(node: dict, where: str) -> list:
    return _items(node.get("data_tests"), f"data_tests of {where}") + _items(node.get("tests"), f"tests of {where}")


def read(text: str) -> tuple[list[Test], list[str]]:
    """The tests in the file, and the ones this app cannot run."""
    found: dict[Test, None] = {}
    skipped: list[str] = []

    def add(raw, table: str, column: str | None) -> None:
        t = _one(raw, table, column, skipped)
        if t:
            found[t] = None

    for node in _tables(load(text)):
        name = node["name"]
        for raw in _tests(node, name):
            add(raw, name, None)
        for c in _items(node.get("columns"), f"columns of {name}"):
            c = _named(c, "column")
            for raw in _tests(c, f"{name}.{c['name']}"):
                add(raw, name, c["name"])
    if len(found) > 150:
        raise Wrong("More than 150 tests in one file. Paste the part you want to try.")
    return list(found), skipped


def _one(raw, table: str, column: str | None, skipped: list[str]) -> Test | None:
    where = f"{table}.{column}" if column else table
    if isinstance(raw, str):
        kind, body = raw, {}
    elif isinstance(raw, dict) and len(raw) >= 1 and isinstance(next(iter(raw)), str):
        kind = next(iter(raw))
        body = raw[kind]
        if body is None:
            body = {}
        if kind in ("name", "test_name"):
            kind, body = str(raw.get("test_name", "")), {k: v for k, v in raw.items() if k not in ("name", "test_name")}
        if not isinstance(body, dict):
            raise Wrong(f"The arguments of {kind} on {where} must be written as name: value.")
    else:
        raise Wrong(f"A test on {where} cannot be read.")
    full = kind if kind in KINDS else SHORT.get(kind.split(".")[-1])
    if full is None:
        skipped.append(f"{kind} on {where}")
        return None
    config = body.get("config") or {}
    if "where" in body or isinstance(config, dict) and "where" in config:
        skipped.append(f"{kind} on {where}, because it has a where clause")
        return None
    inner = body.get("arguments")
    given = {**{k: v for k, v in body.items() if k not in ("config", "arguments", "name", "description", "severity")}, **(inner if isinstance(inner, dict) else {})}
    severity = body.get("severity") or (config.get("severity") if isinstance(config, dict) else None)
    needs_column, needed, optional, _ = KINDS[full]
    if needs_column and column is None:
        column = given.pop("column_name", None)
        if not isinstance(column, str):
            raise Wrong(f"{kind} on {table} belongs under a column.")
    for key in needed:
        if given.get(key) is None:
            raise Wrong(f"{kind} on {where} needs {key}.")
    unknown = [k for k in given if k not in needed + optional]
    if unknown:
        raise Wrong(f"{kind} on {where} has {unknown[0]}, which is not read here.")
    if full == RANGE and not any(given.get(k) is not None for k in optional):
        raise Wrong(f"{kind} on {where} needs min_value or max_value.")
    args = tuple(sorted((k, _value(full, k, v, where)) for k, v in given.items() if v is not None))
    return Test(full, table, None if not needs_column else column, args, str(severity).lower() == "warn")


def _value(kind: str, key: str, v, where: str):
    if key in ("values", "combination_of_columns", "group_by_columns", "group_by", "by"):
        v = [v] if isinstance(v, str) else v
        if not isinstance(v, list) or not v or len(v) > 200 or any(isinstance(x, list | dict) for x in v):
            raise Wrong(f"{key} on {where} must be a list of 1 to 200 values.")
        return tuple(str(x) for x in v)
    if key in ("min_value", "max_value", "at_least", "max_percent", "interval", "value"):
        if isinstance(v, bool) or not isinstance(v, int | float) or not abs(v) < 1e15:
            raise Wrong(f"{key} on {where} must be a number.")
        if key in ("interval", "value"):
            if v != int(v) or not 0 <= v <= 10_000:
                raise Wrong(f"{key} on {where} must be a whole number from 0 to 10,000.")
            return int(v)
        if key == "max_percent" and v < 0:
            raise Wrong(f"max_percent on {where} cannot be below 0.")
        return v
    if key == "datepart" and v != "day":
        raise Wrong(f"recency on {where} is read with datepart: day only.")
    if key == "to":
        m = re.fullmatch(r"\s*(?:ref\(\s*['\"](\w+)['\"]\s*\)|source\(\s*['\"]\w+['\"]\s*,\s*['\"](\w+)['\"]\s*\)|(\w+))\s*", str(v))
        if not m:
            raise Wrong(f"{kind.split('.')[-1]} on {where}: write to as ref('table') or source('source', 'table').")
        return next(g for g in m.groups() if g)
    return str(v)


def _written(t: Test, source: dict[str, str]):
    if not t.args:
        return t.kind
    args = {}
    for k, v in t.args:
        if k == "to":
            v = f"source('{source[v]}', '{v}')" if v in source else f"ref('{v}')"
        args[k] = list(v) if isinstance(v, tuple) else v
    return {t.kind: {"arguments": args}}


def add(text: str, tests: list[Test]) -> str:
    """The same file with the tests written in at the right place. Comments are lost on the way."""
    data = load(text)
    source = {t["name"]: s.get("name", "source") for s in _items(data.get("sources"), "sources") for t in _items(s.get("tables"), "tables")}
    nodes = {n["name"]: n for n in _tables(data)}
    for t in tests:
        node = nodes.get(t.table)
        if node is None:
            node = {"name": t.table}
            if t.table.startswith("raw_") and data.get("sources"):
                first = data["sources"][0]
                first["tables"] = _items(first.get("tables"), "tables") + [node]
                source[t.table] = first.get("name", "source")
            else:
                data["models"] = _items(data.get("models"), "models") + [node]
            nodes[t.table] = node
        if t.column:
            columns = node.setdefault("columns", [])
            place = next((c for c in columns if c.get("name") == t.column), None)
            if place is None:
                place = {"name": t.column}
                columns.append(place)
        else:
            place = node
        key = "tests" if "tests" in place and "data_tests" not in place else "data_tests"
        place[key] = _items(place.get(key), key) + [_written(t, source)]
    return yaml.safe_dump(data, sort_keys=False, width=100)


__all__ = ["CHANGE", "COMBO", "LENGTH", "PROPORTION", "RANGE", "RECENCY", "TOTAL", "add", "load", "read"]

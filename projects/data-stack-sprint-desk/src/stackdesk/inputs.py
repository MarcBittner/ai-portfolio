"""Reads the six exports into one checked set of facts. A bad file is refused with its name and the reason."""
import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from graphlib import CycleError, TopologicalSorter

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .billing import CREDITS

FILES = ("manifest.json", "query_history.csv", "reads.csv", "connector_usage.csv", "warehouses.csv", "team.yaml")
NODE_ID = re.compile(r'"node_id":\s*"([^"]+)"')
LOAD = re.compile(r"\b(?:MERGE|COPY|INSERT(?:\s+OVERWRITE)?)\s+INTO\s+([\w$\".]+)", re.I)


class InputError(ValueError):
    def __init__(self, file: str, problem: str):
        super().__init__(f"{file}: {problem}")
        self.problems = [{"file": file, "problem": problem}]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Tier(Strict):
    up_to_million: float | None = Field(default=None, gt=0)
    per_million: float = Field(ge=0)


class Prices(Strict):
    credit: float = Field(ge=0, le=1000)
    engineer_hour: float = Field(ge=0)
    connector_rows: list[Tier] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def tiers_climb(self):
        tops = [t.up_to_million for t in self.connector_rows]
        if tops[-1] is not None or None in tops[:-1] or tops[:-1] != sorted(set(tops[:-1])):
            raise ValueError("connector_rows must climb, and only the last tier leaves out up_to_million")
        return self


class Person(Strict):
    name: str = Field(min_length=1, max_length=60)
    hours: float = Field(ge=0, le=400)
    knows: list[str] = []
    learning: list[str] = []


class Hours(Strict):
    stop: float = Field(default=3, ge=0)
    slow_load: float = Field(default=2, ge=0, alias="slow-load")
    slow_build: float = Field(default=4, ge=0, alias="slow-build")
    setting: float = Field(default=1, ge=0)
    fix: float = Field(default=8, ge=0)


class Team(Strict):
    prices: Prices
    people: list[Person] = Field(min_length=1, max_length=12)
    hours: Hours = Hours()
    hours_by_item: dict[str, float] = {}
    pipeline_users: list[str] = []
    unwritten_promise_hours: float = Field(default=24, gt=0)
    hours_per_failure: float = Field(default=0.1, ge=0)
    work_carried_over: float = Field(default=1, ge=0, le=1)

    @model_validator(mode="after")
    def names_differ(self):
        if len({p.name for p in self.people}) != len(self.people):
            raise ValueError("people: two people have the same name")
        return self


@dataclass
class Node:
    id: str
    name: str
    raw: bool
    parents: list[str]
    fqn: list[str]
    materialized: str = "table"
    relation: str = ""
    connector: str = ""
    table: str = ""
    rows: float = 0
    children: list[str] = field(default_factory=list)


@dataclass
class Exposure:
    id: str
    name: str
    kind: str
    owner: str
    parents: list[str]
    promise: float | None
    fqn: list[str]


@dataclass
class Run:
    node: str | None
    warehouse: str
    start: float
    end: float
    ok: bool
    error: str


@dataclass
class Warehouse:
    size: str
    suspend: float
    shared: bool = False


@dataclass
class Facts:
    nodes: dict[str, Node]
    exposures: dict[str, Exposure]
    reads: dict[str, list[tuple[date, str]]]
    first_read: date | None
    last_read: date | None
    runs: list[Run]
    warehouses: dict[str, Warehouse]
    connectors: dict[str, float]
    team: Team
    began: float
    as_of: float
    warnings: list[str]

    @property
    def days(self) -> float:
        return max((self.as_of - self.began) / 86400, 1 / 24)

    @property
    def today(self) -> date:
        return datetime.fromtimestamp(self.as_of, UTC).date()


def rows(name: str, text: str, need: set[str]):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    try:
        have = {(h or "").strip().upper() for h in reader.fieldnames or []}
    except csv.Error as e:
        raise InputError(name, f"line 1: {e}") from None
    if need - have:
        raise InputError(name, f"missing column {', '.join(sorted(need - have))}")
    try:
        for r in reader:
            yield reader.line_num, {k.strip().upper(): (v or "").strip() for k, v in r.items() if k}
    except csv.Error as e:
        raise InputError(name, f"line {reader.line_num}: {e}") from None


def moment(text: str) -> float:
    text = re.sub(r"\s+(?=[+-]\d{2}:?\d{2}$)", "", text)
    t = datetime.fromisoformat(text)
    if not 1970 < t.year < 9999:
        raise ValueError(f"{text} is out of range")
    return (t if t.tzinfo else t.replace(tzinfo=UTC)).timestamp()


def number(text: str) -> float:
    v = float(text or 0)
    if not 0 <= v < 1e15:
        raise ValueError(f"{text} is out of range")
    return v


def relation(*parts: str | None) -> str:
    return ".".join(p for p in parts if p).replace('"', "").upper()


def read_team(text: str) -> Team:
    name = "team.yaml"
    try:
        if any(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text)):
            raise InputError(name, "YAML aliases are not accepted")
        data = yaml.safe_load(text)
    except (yaml.YAMLError, RecursionError) as e:
        raise InputError(name, f"not valid YAML: {str(e).splitlines()[0]}") from None
    if not isinstance(data, dict):
        raise InputError(name, "expected prices, people and hours")
    try:
        return Team.model_validate(data)
    except ValidationError as e:
        said = [f"{'.'.join(map(str, x['loc'])) or 'file'}: {x['msg']}" for x in e.errors()[:4]]
        raise InputError(name, "; ".join(said)) from None


def read_manifest(text: str) -> tuple[dict[str, Node], dict[str, Exposure], dict[str, str], dict[str, str]]:
    name = "manifest.json"
    try:
        m = json.loads(text)
    except (ValueError, RecursionError):
        raise InputError(name, "not valid JSON") from None
    for part in ("nodes", "sources", "exposures"):
        if not isinstance(m, dict) or not isinstance(m.get(part, {}), dict):
            raise InputError(name, f"{part} must be an object, as dbt writes it")
    nodes, exposures, relations, tests = {}, {}, {}, {}
    try:
        for i, n in {**m.get("sources", {}), **m.get("nodes", {})}.items():
            raw = n["resource_type"] == "source"
            if n["resource_type"] == "test":
                up = [p for p in n.get("depends_on", {}).get("nodes", []) if not p.startswith("source.")]
                tests[i] = n.get("attached_node") or (up[-1] if up else "")
            if not raw and n["resource_type"] not in ("model", "snapshot", "seed"):
                continue
            label = f"{n.get('source_name') or n['schema']}.{n['name']}" if raw else n["name"]
            nodes[i] = Node(i, label, raw, [] if raw else list(dict.fromkeys(n.get("depends_on", {}).get("nodes", []))),
                            list(n.get("fqn") or [n["name"]]), (n.get("config") or {}).get("materialized") or "table")
            nodes[i].relation = relation(n.get("database"), n["schema"],
                                         n.get("identifier") or n.get("alias") or n["name"])
            relations[nodes[i].relation] = i
        for i, e in m.get("exposures", {}).items():
            meta = {**(e.get("meta") or {}), **((e.get("config") or {}).get("meta") or {})}
            promise = meta.get("fresh_within_hours")
            owner = e.get("owner") or {}
            exposures[i] = Exposure(i, e.get("label") or e["name"], e.get("type", "dashboard"),
                                    owner.get("name") or owner.get("email") or "no owner",
                                    list(e.get("depends_on", {}).get("nodes", [])),
                                    float(promise) if promise and float(promise) > 0 else None,
                                    list(e.get("fqn") or [e["name"]]))
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        raise InputError(name, f"an entry is not shaped as dbt writes it ({type(e).__name__}: {e})") from None
    if not nodes:
        raise InputError(name, "nodes: no model or source found")
    for n in nodes.values():
        n.parents = [p for p in n.parents if p in nodes]
        for p in n.parents:
            nodes[p].children.append(n.id)
    for e in exposures.values():
        e.parents = [p for p in e.parents if p in nodes]
    try:
        TopologicalSorter({n.id: n.parents for n in nodes.values()}).prepare()
    except CycleError:
        raise InputError(name, "nodes depend on each other in a circle") from None
    return nodes, exposures, relations, tests


def build_facts(files: dict[str, str]) -> Facts:
    team = read_team(files["team.yaml"])
    nodes, exposures, relations, tests = read_manifest(files["manifest.json"])
    warnings = []

    name, warehouses = "warehouses.csv", {}
    for line, r in rows(name, files[name], {"NAME", "SIZE", "AUTO_SUSPEND"}):
        size = re.sub(r"[^A-Z0-9]", "", r["SIZE"].upper())
        if size not in CREDITS:
            raise InputError(name, f"line {line}: size {r['SIZE']!r} is not a warehouse size")
        try:
            warehouses[r["NAME"]] = Warehouse(size, number(r["AUTO_SUSPEND"]))
        except ValueError:
            raise InputError(name, f"line {line}: AUTO_SUSPEND must be seconds") from None

    name, connectors = "connector_usage.csv", {}
    raw_tables = {".".join(k.split(".")[-2:]): i for k, i in relations.items() if nodes[i].raw}
    for line, r in rows(name, files[name], {"CONNECTOR", "SCHEMA_NAME", "TABLE_NAME", "SYNC_MINUTES", "PAID_ROWS"}):
        key = relation(r["SCHEMA_NAME"], r["TABLE_NAME"])
        if key not in raw_tables:
            i = f"raw:{key}"
            nodes[i] = Node(i, f"{r['SCHEMA_NAME']}.{r['TABLE_NAME']}".lower(), True, [], [], relation=key)
            raw_tables[key] = i
        n = nodes[raw_tables[key]]
        try:
            n.connector, n.table, n.rows = r["CONNECTOR"], r["TABLE_NAME"], number(r["PAID_ROWS"])
            connectors[n.connector] = number(r["SYNC_MINUTES"])
        except ValueError:
            raise InputError(name, f"line {line}: SYNC_MINUTES and PAID_ROWS must be numbers of 0 or more") from None

    def find(table: str) -> str | None:
        key = relation(table)
        if key in relations:
            return relations[key]
        orphan = raw_tables.get(".".join(key.split(".")[-2:]))
        return orphan if orphan and orphan.startswith("raw:") else None

    name, runs, unknown, unsized = "query_history.csv", [], set(), set()
    pipeline = {u.upper() for u in team.pipeline_users}
    for line, r in rows(name, files[name], {"START_TIME", "END_TIME", "WAREHOUSE_NAME", "EXECUTION_STATUS"}):
        if not r["WAREHOUSE_NAME"]:
            continue
        try:
            start, end = moment(r["START_TIME"]), moment(r["END_TIME"])
        except ValueError:
            raise InputError(name, f"line {line}: START_TIME and END_TIME must be timestamps") from None
        if end < start:
            raise InputError(name, f"line {line}: the query ends before it starts")
        text = r.get("QUERY_TEXT", "")
        node_id = r.get("NODE_ID") or (m.group(1) if (m := NODE_ID.search(text)) else "")
        table = r.get("LOADED_TABLE") or (m.group(1) if not node_id and (m := LOAD.search(text)) else "")
        node = tests.get(node_id, node_id) if node_id else find(table) if table else None
        if node and node not in nodes:
            unknown.add(node)
            node = None
        wh = r["WAREHOUSE_NAME"]
        if wh not in warehouses:
            unsized.add(wh)
            continue
        if r.get("USER_NAME", "").upper() not in pipeline and not node:
            warehouses[wh].shared = True
        runs.append(Run(node, wh, start, end, r["EXECUTION_STATUS"].upper().startswith("SUCCE"),
                        r.get("ERROR_MESSAGE", "")[:200]))
    if not runs:
        raise InputError(name, "no query ran on a warehouse named in warehouses.csv")
    if unknown:
        warnings.append(f"{len(unknown)} dbt nodes in the query history are not in the manifest. "
                        "Their cost is kept, and nothing is advised about them.")
    if unsized:
        warnings.append(f"Queries on {', '.join(sorted(unsized))} are left out: no size in warehouses.csv.")

    name, reads, days = "reads.csv", {}, []
    for line, r in rows(name, files[name], {"READ_DAY", "USER_NAME", "OBJECT_NAME"}):
        try:
            day = date.fromisoformat(r["READ_DAY"][:10])
        except ValueError:
            raise InputError(name, f"line {line}: READ_DAY must be a date") from None
        if r["USER_NAME"].upper() in pipeline:
            continue
        days.append(day)
        if node := find(r["OBJECT_NAME"]):
            reads.setdefault(node, []).append((day, r["USER_NAME"]))
    facts = Facts(nodes, exposures, reads, min(days, default=None), max(days, default=None), runs, warehouses,
                  connectors, team, min(r.start for r in runs), max(r.end for r in runs), warnings)
    if facts.days < 5:
        warnings.append(f"The query history covers {facts.days:.1f} days. Monthly figures are a rough guess below 5.")
    return facts

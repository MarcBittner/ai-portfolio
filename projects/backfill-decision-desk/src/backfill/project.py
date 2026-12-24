"""Loads the parts of a dbt manifest.json that a repair depends on."""

import copy
import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

SAMPLE = Path(__file__).parent / "sample" / "manifest.json"
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_$]*")
RELATION = re.compile(r'(["`]?[\w$-]+["`]?\.){0,2}["`]?[\w$-]+["`]?')
MAX_NODES = 1500


class ProjectError(ValueError):
    pass


@dataclass
class Source:
    uid: str
    name: str
    path: tuple[str, ...]
    columns: list[str]
    date_column: str | None
    keep_days: int | None


@dataclass
class Model:
    uid: str
    name: str
    path: tuple[str, ...]
    relation: str
    kind: str  # view, table, incremental or snapshot
    strategy: str
    keys: list[str]
    day: str | None
    sql: str
    inputs: list[str]
    released: bool
    fixed: float
    per_day: float
    timed: bool


@dataclass
class Product:
    uid: str
    name: str
    label: str
    owner: str
    inputs: list[str]
    due: str | None
    tier: int
    ai: bool


@dataclass
class Project:
    sources: dict[str, Source]
    models: dict[str, Model]  # inputs come before the models that read them
    products: list[Product]
    by_path: dict[tuple[str, ...], str] = field(default_factory=dict)
    trees: dict[str, dict] = field(default_factory=dict)  # parsed SQL, for the length of one request

    def find(self, path: tuple[str, ...]) -> str | None:
        return self.by_path.get(path)

    def source(self, name: str) -> Source | None:
        return next((s for s in self.sources.values() if s.name == name), None)


@lru_cache(maxsize=1)
def _sample_text() -> str:
    return SAMPLE.read_text()


def sample_manifest() -> dict:
    return json.loads(_sample_text())


def _path(entry: dict) -> tuple[str, ...]:
    relation = entry.get("relation_name")
    if relation:
        if not isinstance(relation, str) or not RELATION.fullmatch(relation):
            raise ProjectError(f"{entry.get('name')}: relation_name is not a plain table name")
        return tuple(p.strip('"`').lower() for p in re.findall(r'["`][^"`]+["`]|[^.]+', relation) if p != ".")
    return (str(entry.get("identifier") or entry.get("alias") or entry["name"]).lower(),)


def _meta(entry: dict) -> dict:
    return {**(entry.get("meta") or {}), **((entry.get("config") or {}).get("meta") or {})}


def _column(value, where: str) -> str | None:
    if isinstance(value, dict):
        value = value.get("field")
    if not value or not isinstance(value, str):
        return None
    if not IDENT.fullmatch(value):
        raise ProjectError(f"{where}: {value[:60]!r} is not a plain column name")
    return value.lower()


def _number(value, default: float, where: str) -> float:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100_000:
        raise ProjectError(f"{where}: minutes must be a number from 0 to 100000")
    return float(value)


def _model(uid: str, n: dict) -> Model:
    config, meta, name = n.get("config") or {}, _meta(n), str(n["name"])
    made = str(config.get("materialized") or "view")
    kind = "snapshot" if n.get("resource_type") == "snapshot" else {
        "view": "view", "ephemeral": "view", "incremental": "incremental", "snapshot": "snapshot"}.get(made, "table")
    keys = config.get("unique_key") or []
    keys = [_column(k, name) for k in ([keys] if isinstance(keys, str) else keys)]
    strategy = config.get("incremental_strategy") or ("merge" if keys else "append")
    minutes = meta.get("minutes") if isinstance(meta.get("minutes"), dict) else {}
    seconds = n.get("run_seconds")
    ran = _number(seconds, 0, name) / 60 if seconds is not None else None
    fixed_default, day_default = (1.0, 1.0) if ran is None else (0.0, ran) if kind == "incremental" else (ran, 0.0)
    sql = n.get("compiled_code") or ""
    return Model(
        uid, name, _path(n), n.get("relation_name") or name, kind, str(strategy), [k for k in keys if k],
        _column(meta.get("partition_by") or config.get("event_time") or config.get("partition_by"), name),
        str(sql).strip().rstrip(";"), list((n.get("depends_on") or {}).get("nodes") or []), bool(meta.get("released")),
        _number(minutes.get("fixed"), fixed_default, name), _number(minutes.get("per_day"), day_default, name),
        bool(minutes) or ran is not None,
    )


def _ordered(models: dict[str, Model]) -> dict[str, Model]:
    waiting = {u: {i for i in m.inputs if i in models} for u, m in models.items()}
    out: dict[str, Model] = {}
    while waiting:
        ready = [u for u, needs in waiting.items() if not needs]
        if not ready:
            raise ProjectError("the models depend on each other in a circle")
        for u in ready:
            out[u] = models[u]
            del waiting[u]
        for needs in waiting.values():
            needs.difference_update(ready)
    return out


def load_project(manifest: dict) -> Project:
    if not isinstance(manifest, dict) or not isinstance(manifest.get("nodes"), dict):
        raise ProjectError("This is not a dbt manifest.json: it has no nodes.")
    manifest = copy.copy(manifest)
    if len(manifest["nodes"]) > MAX_NODES:
        raise ProjectError(f"This manifest has more than {MAX_NODES} nodes.")
    try:
        sources = {}
        for uid, s in (manifest.get("sources") or {}).items():
            meta = _meta(s)
            keep = meta.get("keep_days")
            sources[uid] = Source(
                uid, f"{s.get('source_name')}.{s['name']}", _path(s), [c.lower() for c in s.get("columns") or {}],
                _column(meta.get("partition_by") or (s.get("config") or {}).get("event_time") or s.get("loaded_at_field"), s["name"]),
                keep if isinstance(keep, int) and keep > 0 else None)
        models = {u: _model(u, n) for u, n in manifest["nodes"].items() if n.get("resource_type") in ("model", "snapshot", "seed")}
        products = []
        for uid, e in (manifest.get("exposures") or {}).items():
            meta = _meta(e)
            products.append(Product(
                uid, str(e["name"]), str(e.get("label") or e["name"]), str((e.get("owner") or {}).get("name") or "its owner"),
                list((e.get("depends_on") or {}).get("nodes") or []), meta.get("due") or None,
                1 if meta.get("tier") == 1 else 2, e.get("type") == "ml" or bool(meta.get("ai"))))
    except (KeyError, TypeError, AttributeError) as e:
        raise ProjectError(f"This manifest.json is not shaped as expected near {e}.") from None
    project = Project(sources, _ordered(models), products)
    seen: dict[tuple[str, ...], set[str]] = {}
    for entry in [*sources.values(), *models.values()]:
        for i in range(len(entry.path)):
            seen.setdefault(entry.path[i:], set()).add(entry.uid)
    project.by_path = {p: next(iter(u)) for p, u in seen.items() if len(u) == 1}
    return project

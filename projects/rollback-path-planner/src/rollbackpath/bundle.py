"""Reads the files of one release. What cannot be read is reported, never assumed to be fine."""
import csv
import io
import json
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import yaml

from .queries import check
from .schema import Change, Schema
from .sqltext import NotRead, SqlError, Statement, statements

SAMPLE = Path(__file__).parent / "sample"
LAYERS = {
    "argocd/application.yaml": "Argo CD application",
    "k8s/previous.yaml": "Old Kubernetes manifests",
    "k8s/current.yaml": "New Kubernetes manifests",
    "ecs/worker.previous.json": "Old ECS task definition",
    "ecs/worker.current.json": "New ECS task definition",
    "ecr/images.json": "Container images",
    "db/schema.before.sql": "Schema before the release",
    "db/migration.up.sql": "Migration",
    "db/migration.down.sql": "Down migration",
    "db/table_sizes.csv": "Table sizes",
    "db/queries.previous.sql": "Statements of the old release",
    "db/queries.current.sql": "Statements of the new release",
    "api/openapi.previous.yaml": "Routes of the old API",
    "mobile/calls.csv": "Calls from released apps",
    "flags.json": "Feature flags",
    "terraform/plan.json": "Infrastructure plan",
    "settings.yaml": "Time estimates",
}
MUST_HAVE = ("db/schema.before.sql", "db/migration.up.sql", "db/queries.previous.sql")
SETTINGS = {"failing": "", "hotfix_minutes": 45, "strict_sql": True, "rebuild_mb_per_minute": 2400,
            "flag_minutes": 1, "argo_rollout_minutes": 4, "ecs_rollout_minutes": 3, "image_build_minutes": 12,
            "small_step_minutes": 1}


MAX_STATEMENTS = 1500


class NoAliases(yaml.SafeLoader):
    """A few lines of nested YAML aliases can unfold into gigabytes, so they are refused."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("YAML aliases (*name) are not read")
        return super().compose_node(parent, index)


def _yaml(text: str):
    return yaml.load(text, NoAliases)


class BadBundle(Exception):
    """The files do not allow any answer."""


@dataclass
class Service:
    name: str
    platform: str  # argocd or ecs
    image: str = ""
    refs: list[str] = field(default_factory=list)  # every name, address or ARN the workload mentions
    active: bool = True
    revision: str = ""


@dataclass
class Query:
    statement: Statement
    service: str
    where: str
    flag: str


@dataclass
class Flag:
    key: str
    on: bool
    read_by: list[str]


@dataclass
class Deleted:
    address: str
    type: str
    names: list[str]
    recovery_days: int


@dataclass
class Release:
    settings: dict
    before: Schema
    after: Schema
    up: list[Change]
    previous: list[Query]
    current: list[Query]
    migration: str = ""
    down_sql: str = ""
    app: dict = field(default_factory=dict)
    old: list[Service] = field(default_factory=list)
    new: list[Service] = field(default_factory=list)
    hook: str = ""  # command of a job the old manifests run before every sync
    images: set[str] | None = None
    sizes: dict[str, float] = field(default_factory=dict)
    routes: set[str] | None = None
    calls: list[tuple[str, str, int]] = field(default_factory=list)
    flags: dict[str, Flag] = field(default_factory=dict)
    deleted: list[Deleted] = field(default_factory=list)
    coverage: list[dict] = field(default_factory=list)
    remembered: dict = field(default_factory=dict)

    @property
    def partly_checked(self) -> bool:
        return any(c["state"] not in ("read", "not used") for c in self.coverage)

    @property
    def migrates_on_sync(self) -> bool:
        """Knex stops when its table names a migration file that the image does not hold."""
        return "knex" in self.hook and "migrate" in self.hook and bool(self.up)

    def size(self, table: str) -> float | None:
        return self.sizes.get(table)


@cache
def _sample() -> dict[str, str]:
    return {str(p.relative_to(SAMPLE)): p.read_text() for p in sorted(SAMPLE.rglob("*")) if p.is_file()}


def sample_files() -> dict[str, str]:
    return dict(_sample())


def plain_route(route: str) -> str:
    """'get /v2/staff/{staffId}/' and 'GET /v2/staff/:id' are the same route."""
    parts = route.split()
    if len(parts) != 2:
        return route.strip()
    path = re.sub(r"\{[^}]*\}|:[A-Za-z_]\w*", "{}", parts[1].split("?")[0].rstrip("/"))
    return f"{parts[0].upper()} {path}"


def _strings(node) -> list[str]:
    if isinstance(node, dict):
        return [s for v in node.values() for s in _strings(v)]
    if isinstance(node, list):
        return [s for v in node for s in _strings(v)]
    return [node] if isinstance(node, str) else []


def _kubernetes(text: str) -> tuple[list[Service], str]:
    services, hook = [], ""
    for doc in yaml.load_all(text, NoAliases):
        if not isinstance(doc, dict):
            continue
        meta = doc.get("metadata") or {}
        pod = ((doc.get("spec") or {}).get("template") or {}).get("spec") or {}
        containers = pod.get("containers") or []
        if doc.get("kind") in ("Deployment", "StatefulSet", "Rollout") and containers:
            services.append(Service(meta["name"], "argocd", containers[0].get("image", ""), _strings(pod)))
        elif doc.get("kind") == "Job" and "Sync" in (meta.get("annotations") or {}).get(
                "argocd.argoproj.io/hook", ""):
            c = containers[0]
            hook = " ".join([*(c.get("command") or []), *(c.get("args") or [])])
    if not services:
        raise ValueError("no Deployment in this file")
    return services, hook


def _task(text: str) -> list[Service]:
    d = json.loads(text)
    d = d.get("taskDefinition", d)
    c = d["containerDefinitions"][0]
    return [Service(d["family"], "ecs", c["image"], _strings(d["containerDefinitions"]),
                    d.get("status", "ACTIVE") == "ACTIVE", f"{d['family']}:{d['revision']}")]


def _application(text: str) -> dict:
    d = _yaml(text)
    spec, status = d["spec"], d.get("status") or {}
    automated = (spec.get("syncPolicy") or {}).get("automated")
    source = spec.get("source") or {}
    now = (status.get("sync") or {}).get("revision", "")
    older = [h for h in status.get("history") or [] if str(h.get("revision")) != str(now)]
    if not older:
        raise ValueError("status.history holds no earlier revision to go back to")
    back = max(older, key=lambda h: h["id"])
    return {"name": d["metadata"]["name"], "target": source.get("targetRevision", "HEAD"),
            "autosync": automated is not None and automated.get("enabled", True) is not False,
            "sync_flags": "".join(f" {flag}" for key, flag in (("prune", "--auto-prune"), ("selfHeal", "--self-heal"))
                                  if (automated or {}).get(key)),
            "back_id": back["id"], "back_revision": str(back["revision"]), "now": str(now)}


def _images(text: str) -> set[str]:
    out = set()
    for d in json.loads(text)["imageDetails"]:
        out |= {f"{d['repositoryName']}:{t}" for t in d.get("imageTags") or []}
        if d.get("imageDigest"):
            out.add(f"{d['repositoryName']}@{d['imageDigest']}")
    return out


def _plan(text: str) -> tuple[list[Deleted], list[str]]:
    out, replaced = [], []
    for r in json.loads(text)["resource_changes"]:
        change = r["change"]
        if sorted(change["actions"]) == ["create", "delete"]:
            replaced.append(r["address"])
        if change["actions"] != ["delete"]:
            continue
        before = change.get("before") or {}
        names = [str(before[k]) for k in ("arn", "name", "id", "url", "bucket", "address", "endpoint") if before.get(k)]
        days = before.get("recovery_window_in_days")
        out.append(Deleted(r["address"], r["type"], names, 30 if days is None else int(days)))
    return out, replaced


def _flags(text: str) -> dict[str, Flag]:
    return {f["key"]: Flag(f["key"], bool(f["on"]), list(f.get("read_by") or [])) for f in json.loads(text)["flags"]}


def _routes(text: str) -> set[str]:
    verbs = {"get", "post", "put", "patch", "delete", "head", "options"}
    return {plain_route(f"{verb} {path}") for path, item in (_yaml(text)["paths"] or {}).items()
            for verb in item if verb in verbs}


def _calls(text: str) -> list[tuple[str, str, int]]:
    return [(r["app_version"], r["route"].strip(), int(r["calls_24h"])) for r in csv.DictReader(io.StringIO(text))]


def _sizes(text: str) -> dict[str, float]:
    return {r["table_name"]: float(r["size_mb"]) for r in csv.DictReader(io.StringIO(text))}


def _settings(text: str, override: dict) -> dict:
    given = (_yaml(text) or {}) if text else {}
    if not isinstance(given, dict):
        raise ValueError("expected 'name: value' lines")  # noqa: TRY004
    out = SETTINGS | {k: v for k, v in (given | override).items() if k in SETTINGS and v is not None}
    for key, default in SETTINGS.items():
        if key.endswith("minutes") or key == "rebuild_mb_per_minute":
            out[key] = float(out[key])
            if not 0 <= out[key] <= 1e6 or (key == "rebuild_mb_per_minute" and out[key] == 0):
                raise ValueError(f"{key} is out of range")
        elif isinstance(default, bool) and not isinstance(out[key], bool):
            raise ValueError(f"{key} must be true or false")
    return out | {"failing": str(out["failing"])}


def _queries(text: str, untagged: str) -> list[Query]:
    return [Query(s, s.tags.get("service") or untagged, s.tags.get("route") or f"line {s.line}", s.tags.get("flag", ""))
            for s in _limited(text, "A file with statements")]


def _limited(text: str, path: str) -> list[Statement]:
    found = statements(text)
    if len(found) > MAX_STATEMENTS:
        raise BadBundle(f"{path} holds {len(found)} statements. The limit is {MAX_STATEMENTS}.")
    return found


def migrate(schema: Schema, text: str, path: str) -> list[Change]:
    out = []
    for s in _limited(text, path):
        try:
            out.append(schema.apply(s))
        except (NotRead, SqlError) as e:
            code = f"MySQL error {e.code}: " if isinstance(e, SqlError) else ""
            raise BadBundle(f"{path}, line {s.line}: {code}{e}") from e
        except (IndexError, ValueError, AttributeError) as e:
            raise BadBundle(f"{path}, line {s.line}: this statement cannot be read") from e
    return out


def read(files: dict[str, str], override: dict | None = None) -> Release:
    for path in MUST_HAVE:
        if not files.get(path, "").strip():
            raise BadBundle(f"{path} is empty. The schema, the migration and the old statements are needed for any answer.")
    coverage: dict[str, dict] = {}

    def layer(path: str, state: str, note: str = "") -> None:
        coverage[path] = {"path": path, "layer": LAYERS[path], "state": state, "note": note}

    def parse(path: str, reader, empty):
        if path not in files or not files[path].strip():
            layer(path, "missing", "not given, so not checked")
            return empty
        try:
            got = reader(files[path])
        except (ValueError, KeyError, TypeError, AttributeError, IndexError, yaml.YAMLError, csv.Error) as e:
            what = f"{e} is missing in it" if isinstance(e, KeyError) else str(e).split("\n")[0]
            layer(path, "unreadable", f"cannot be read: {what}"[:200])
            return empty
        layer(path, "read")
        return got

    try:
        settings = _settings(files.get("settings.yaml", ""), override or {})
        layer("settings.yaml", "read")
    except (ValueError, TypeError, yaml.YAMLError) as e:
        raise BadBundle(f"settings.yaml: {str(e).splitlines()[0]}") from e

    before = Schema()
    migrate(before, files["db/schema.before.sql"], "db/schema.before.sql")
    after = before.copy()
    up = migrate(after, files["db/migration.up.sql"], "db/migration.up.sql")
    for path in MUST_HAVE:
        layer(path, "read")
    tagged = statements(files["db/migration.up.sql"])
    old_k8s, hook = parse("k8s/previous.yaml", _kubernetes, ([], ""))
    new_k8s, _ = parse("k8s/current.yaml", _kubernetes, ([], ""))
    old = old_k8s + parse("ecs/worker.previous.json", _task, [])
    if not old:
        raise BadBundle("No old workload found. Give k8s/previous.yaml or ecs/worker.previous.json.")
    main = old[0].name

    deleted, replaced = parse("terraform/plan.json", _plan, ([], []))
    if replaced:
        layer("terraform/plan.json", "partly", ("replaced, so look by hand whether the old release still finds "
                                                + ", ".join(replaced))[:200])

    release = Release(
        settings=settings, before=before, after=after, up=up,
        previous=_queries(files["db/queries.previous.sql"], main),
        current=parse("db/queries.current.sql", lambda text: _queries(text, main), []),
        migration=next((s.tags["migration"] for s in tagged if "migration" in s.tags), ""),
        down_sql=parse("db/migration.down.sql", str, ""),
        app=parse("argocd/application.yaml", _application, {}),
        old=old,
        new=new_k8s + parse("ecs/worker.current.json", _task, []),
        hook=hook,
        images=parse("ecr/images.json", _images, None),
        sizes=parse("db/table_sizes.csv", _sizes, {}),
        routes=parse("api/openapi.previous.yaml", _routes, None),
        calls=parse("mobile/calls.csv", _calls, []),
        flags=parse("flags.json", _flags, {}),
        deleted=deleted,
    )
    for used, paths in ((old_k8s or new_k8s, ("argocd/application.yaml", "k8s/previous.yaml", "k8s/current.yaml")),
                        ([s for s in release.old + release.new if s.platform == "ecs"],
                         ("ecs/worker.previous.json", "ecs/worker.current.json"))):
        for path in paths:
            if not used and coverage[path]["state"] == "missing":
                layer(path, "not used", "nothing in this release runs there")
    for path, queries, schema in (("db/queries.previous.sql", release.previous, before),
                                  ("db/queries.current.sql", release.current, after)):
        bad = []
        for q in queries:
            try:
                check(q.statement, schema)
            except NotRead as e:
                bad.append(f"line {q.statement.line}: {e}")
        known = {s.name for s in release.old + release.new}
        strangers = sorted({q.service for q in queries} - known)
        if strangers:
            bad.append("no workload is named " + ", ".join(repr(s) for s in strangers) + ", so its statements are left out")
        if bad:
            layer(path, "partly", "; ".join(bad[:4]))
    release.coverage = [coverage[p] for p in LAYERS if p in coverage]
    return release

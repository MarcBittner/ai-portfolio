"""Reads the four files a platform engineer has at hand: Kubernetes YAML, Terraform, pgbouncer.ini, config.php."""

from __future__ import annotations

import configparser
import math
import re
from dataclasses import dataclass, field

import hcl2
import yaml

NAMES = {"sites": "sites.yaml", "database": "database.tf", "pgbouncer": "pgbouncer.ini", "config": "config.php"}
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
PHP_IMAGE_MAX_CHILDREN = 5

GENERAL = {"large": 8, "xlarge": 16, "2xlarge": 32, "4xlarge": 64, "8xlarge": 128, "12xlarge": 192, "16xlarge": 256}
MEMORY_GB = {
    "t": {"micro": 1, "small": 2, "medium": 4, "large": 8, "xlarge": 16, "2xlarge": 32},
    "m": GENERAL,
    "r": {size: gb * 2 for size, gb in GENERAL.items()},
}


class InputError(ValueError):
    pass


@dataclass
class Site:
    name: str
    namespace: str
    db_host: str
    db_name: str
    workers: int
    workers_assumed: bool
    pods_min: int
    pods_max: int
    surge: str
    cron: int = 0
    cron_host: str = ""

    def rollout(self, pods: int) -> int:
        """Pods alive while a release rolls out: Kubernetes rounds a percentage maxSurge up."""
        extra = math.ceil(pods * int(self.surge[:-1]) / 100) if self.surge.endswith("%") else int(self.surge)
        return pods + extra


@dataclass
class Server:
    identifier: str
    instance_class: str
    memory_mb: int
    max_connections: int
    reserved: int
    work_mem_mb: float
    shared_buffers_mb: float


@dataclass
class Pool:
    host: str
    mode: str
    size: int


@dataclass
class Pooler:
    pods: int
    pods_found: bool
    max_client_conn: int
    databases: dict[str, Pool]
    session_mode_default: str
    fallback_size: int
    ignore_startup: str

    def pool(self, db_name: str) -> Pool | None:
        return self.databases.get(db_name) or self.databases.get("*")


@dataclass
class SiteConfig:
    lock_factory: str | None
    session_handler: str | None
    fetch_buffer: int
    options_in_database: bool
    assumed: list[str] = field(default_factory=list)


# --- Kubernetes


def load_docs(text: str) -> list[dict]:
    try:
        docs = list(yaml.load_all(text, Loader=LOADER))
    except (yaml.YAMLError, ValueError, RecursionError) as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" near line {mark.line + 1}" if mark else ""
        raise InputError(f"sites.yaml is not valid YAML{where}.") from exc
    out: list[dict] = []
    for doc in docs:
        if isinstance(doc, dict) and str(doc.get("kind", "")).endswith("List"):
            out += [d for d in doc.get("items") or [] if isinstance(d, dict)]
        elif isinstance(doc, dict):
            out.append(doc)
    return out


def dig(obj, *path, default=None):
    for key in path:
        if not isinstance(obj, dict):
            return default
        obj = obj.get(key)
    return default if obj is None else obj


def ident(doc: dict) -> tuple[str, str]:
    return str(dig(doc, "metadata", "namespace", default="default")), str(dig(doc, "metadata", "name", default=""))


def whole(value, what: str, low: int = 0, high: int = 100_000) -> int:
    try:
        number = int(str(value).strip())
    except ValueError as exc:
        raise InputError(f"{what} must be a whole number, found {str(value)[:40]!r}.") from exc
    if not low <= number <= high:
        raise InputError(f"{what} must be between {low} and {high}, found {number}.")
    return number


def env_of(pod: dict, namespace: str, config_maps: dict) -> dict[str, str]:
    env: dict[str, str] = {}
    for container in dig(pod, "containers", default=[]) or []:
        for ref in dig(container, "envFrom", default=[]) or []:
            env.update(config_maps.get((namespace, dig(ref, "configMapRef", "name")), {}))
        for item in dig(container, "env", default=[]) or []:
            key = dig(item, "valueFrom", "configMapKeyRef")
            value = item.get("value") if isinstance(item, dict) else None
            if key:
                value = config_maps.get((namespace, dig(key, "name")), {}).get(dig(key, "key"))
            if isinstance(item, dict) and value is not None:
                env[str(item.get("name"))] = str(value)
    return env


def fpm_workers(pod: dict, namespace: str, config_maps: dict) -> int | None:
    for volume in dig(pod, "volumes", default=[]) or []:
        data = config_maps.get((namespace, dig(volume, "configMap", "name")), {})
        for text in data.values():
            found = re.search(r"^\s*pm\.max_children\s*=\s*(\S+)", str(text), re.MULTILINE)
            if found:
                return whole(found[1], "sites.yaml: pm.max_children", 1, 5000)
    return None


def is_pooler(doc: dict) -> bool:
    return doc.get("kind") == "Deployment" and ident(doc)[1].startswith("pgbouncer")


def read_sites(text: str) -> tuple[list[Site], int | None]:
    """All sites with a DB_HOST and DB_NAME, and the number of PgBouncer pods if the file shows them."""
    docs = load_docs(text)
    config_maps = {ident(d): dig(d, "data", default={}) for d in docs if d.get("kind") == "ConfigMap"}
    scalers = {
        (ident(d)[0], dig(d, "spec", "scaleTargetRef", "name")): d["spec"]
        for d in docs
        if d.get("kind") == "HorizontalPodAutoscaler" and isinstance(d.get("spec"), dict)
    }
    sites: list[Site] = []
    pooler_pods = None
    for doc in docs:
        if doc.get("kind") != "Deployment":
            continue
        namespace, name = ident(doc)
        replicas = whole(dig(doc, "spec", "replicas", default=1), f"sites.yaml: replicas of {name}")
        scaler = scalers.get((namespace, name))
        low = whole(dig(scaler, "minReplicas", default=1), f"sites.yaml: minReplicas of {name}") if scaler else replicas
        high = (
            whole(dig(scaler, "maxReplicas", default=replicas), f"sites.yaml: maxReplicas of {name}", 1, 2000)
            if scaler
            else replicas
        )
        if is_pooler(doc):
            pooler_pods = max(1, high)
            continue
        pod = dig(doc, "spec", "template", "spec", default={})
        env = env_of(pod, namespace, config_maps)
        if not env.get("DB_HOST") or not env.get("DB_NAME"):
            continue
        surge = str(dig(doc, "spec", "strategy", "rollingUpdate", "maxSurge", default="25%"))
        if dig(doc, "spec", "strategy", "type") == "Recreate":
            surge = "0"
        if not re.fullmatch(r"\d{1,4}%?", surge):
            raise InputError(f"sites.yaml: maxSurge of {name} must be a number or a percentage, found {surge[:40]!r}.")
        workers = fpm_workers(pod, namespace, config_maps)
        sites.append(
            Site(
                name, namespace, env["DB_HOST"], env["DB_NAME"], workers or PHP_IMAGE_MAX_CHILDREN, workers is None,
                min(low, high), high, surge,
            )
        )  # fmt: skip
    if not sites:
        raise InputError("sites.yaml has no Deployment with the environment variables DB_HOST and DB_NAME.")
    for doc in docs:
        if doc.get("kind") != "CronJob":
            continue
        namespace, name = ident(doc)
        job = dig(doc, "spec", "jobTemplate", "spec", default={})
        env = env_of(dig(job, "template", "spec", default={}), namespace, config_maps)
        for site in sites:
            if site.namespace == namespace and site.db_name == env.get("DB_NAME"):
                site.cron += whole(dig(job, "parallelism", default=1), f"sites.yaml: parallelism of {name}", 0, 1000)
                site.cron_host = env.get("DB_HOST", site.db_host)
    seen = [s.name for s in sites]
    for site in sites:
        if seen.count(site.name) > 1:
            site.name = f"{site.namespace}/{site.name}"
        site.cron_host = site.cron_host or site.db_host
    return sites, pooler_pods


# --- Terraform


def clean(value):
    """python-hcl2 keeps the quotes of the source; references stay as ${...}."""
    if isinstance(value, dict):
        return {str(clean(k)): clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, str) and len(value) > 1 and value[0] == value[-1] == '"':
        return value[1:-1]
    return value


def resources(text: str) -> dict[str, dict[str, dict]]:
    try:
        parsed = clean(hcl2.loads(text + "\n"))
    except Exception as exc:  # lark raises many types; none of them says which file
        line = getattr(exc, "line", None)
        where = f" near line {line}" if isinstance(line, int) and line > 0 else ""
        raise InputError(f"database.tf is not valid Terraform{where}.") from exc
    out: dict[str, dict[str, dict]] = {}
    for block in parsed.get("resource", []):
        for kind, named in block.items():
            if isinstance(named, dict):
                out.setdefault(kind, {}).update({k: v for k, v in named.items() if isinstance(v, dict)})
    return out


def memory_gb(instance_class: str) -> int:
    match = re.fullmatch(r"db\.([tmr])\d\w*\.(\w+)", instance_class)
    size = MEMORY_GB[match[1]].get(match[2]) if match else None
    if not size:
        raise InputError(
            f"database.tf: instance_class {instance_class[:60]!r} is not one this check knows. "
            "Write a literal t, m or r class such as db.m6g.xlarge."
        )
    return size


def larger(instance_class: str) -> str | None:
    head, size = instance_class.rsplit(".", 1)
    sizes = list(MEMORY_GB[instance_class[3]])
    at = sizes.index(size) + 1
    return f"{head}.{sizes[at]}" if at < len(sizes) else None


def group_name(instance: dict, groups: dict[str, dict]) -> str | None:
    wanted = str(instance.get("parameter_group_name", ""))
    ref = re.search(r"aws_db_parameter_group\.(\w+)", wanted)
    if ref:
        return ref[1] if ref[1] in groups else None
    return next((k for k, g in groups.items() if g.get("name") == wanted and wanted), None)


def read_server(text: str, identifier: str | None = None) -> list[Server]:
    found = resources(text)
    instances = found.get("aws_db_instance", {})
    if not instances:
        raise InputError("database.tf has no aws_db_instance resource.")
    groups = found.get("aws_db_parameter_group", {})
    out = []
    for label, inst in instances.items():
        name = str(inst.get("identifier", label))
        if identifier and name != identifier:
            continue
        size = str(inst.get("instance_class", ""))
        mem = memory_gb(size)
        group = groups.get(group_name(inst, groups) or "", {})
        params = group.get("parameter", [])
        params = {str(p.get("name")): str(p.get("value")) for p in (params if isinstance(params, list) else [params])}
        default = min(mem * 1024**3 // 9531392, 5000)
        raw = params.get("max_connections", "")
        if not raw or re.fullmatch(r"LEAST\(\{DBInstanceClassMemory/9531392\},\s*5000\)", raw):
            limit = default
        else:
            limit = whole(raw, "database.tf: max_connections", 6, 262143)
        kept = whole(params.get("superuser_reserved_connections", 3), "database.tf: superuser_reserved_connections")
        kept += whole(params.get("reserved_connections", 0), "database.tf: reserved_connections")
        kept += whole(params.get("rds.rds_superuser_reserved_connections", 2), "database.tf: rds reserved connections")
        work = whole(params.get("work_mem", 4096), "database.tf: work_mem", 64, 2**31) / 1024
        buffers = params.get("shared_buffers", "")
        shared = int(buffers) * 8 / 1024 if buffers.isdigit() else mem * 1024 / 4
        out.append(Server(name, size, mem * 1024, limit, kept, work, shared))
    return out


# --- PgBouncer


def read_pooler(text: str, pods: int | None) -> Pooler:
    ini = configparser.RawConfigParser(
        delimiters=("=",), comment_prefixes=(";", "#"), strict=False, default_section="\0", empty_lines_in_values=False
    )
    ini.optionxform = str
    try:
        ini.read_string(text or "[pgbouncer]\n")
    except configparser.Error as exc:
        raise InputError("pgbouncer.ini cannot be read: it needs [databases] and [pgbouncer] sections.") from exc
    main = {k.lower(): v.strip() for k, v in ini.items("pgbouncer")} if ini.has_section("pgbouncer") else {}

    def number(source: dict, key: str, default: int) -> int:
        return whole(source.get(key, default), f"pgbouncer.ini: {key}")

    mode = main.get("pool_mode", "session").lower()
    size = number(main, "default_pool_size", 20)
    reserve = number(main, "reserve_pool_size", 0)
    cap = number(main, "max_db_connections", 0)
    databases = {}
    for name, value in ini.items("databases") if ini.has_section("databases") else []:
        opts = dict(re.findall(r"(\w+)\s*=\s*('[^']*'|\S+)", value or ""))
        opts = {k: v.strip("'") for k, v in opts.items()}
        this = number(opts, "pool_size", size) + number(opts, "reserve_pool_size", number(opts, "reserve_pool", reserve))
        limit = number(opts, "max_db_connections", cap)
        pool_mode = opts.get("pool_mode", mode).lower()
        if pool_mode not in ("session", "transaction", "statement"):
            raise InputError(f"pgbouncer.ini: pool_mode {pool_mode[:40]!r} is not session, transaction or statement.")
        databases[name.strip().strip('"')] = Pool(opts.get("host", ""), pool_mode, min(this, limit) if limit else this)
    return Pooler(
        pods or 1, pods is not None, number(main, "max_client_conn", 100), databases, mode, size + reserve,
        main.get("ignore_startup_parameters", ""),
    )  # fmt: skip


# --- config.php


def mask_comments(text: str) -> str:
    """Blanks PHP comments but keeps every offset, so a match can be used to edit the original."""
    token = r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|/\*.*?(?:\*/|\Z)|(?://|\#(?!\[))[^\n]*"
    return re.sub(token, lambda m: m[0] if m[0][0] in "'\"" else re.sub(r"[^\n]", " ", m[0]), text, flags=re.DOTALL)


SETTING = {
    "lock_factory": r"\$CFG\s*->\s*lock_factory\s*=\s*([^;]*);",
    "session_handler": r"\$CFG\s*->\s*session_handler_class\s*=\s*([^;]*);",
    "fetchbuffersize": r"['\"]fetchbuffersize['\"]\s*=>\s*([^,\]\)]*)",
    "dbhandlesoptions": r"['\"]dbhandlesoptions['\"]\s*=>\s*([^,\]\)]*)",
}


def last_setting(text: str, key: str) -> re.Match | None:
    """PHP keeps the last assignment."""
    return ([None, *re.finditer(SETTING[key], mask_comments(text))])[-1]


def read_config(text: str) -> SiteConfig:
    def value(key):
        found = last_setting(text, key)
        return found[1].strip().strip("'\"") if found else None

    fetch = value("fetchbuffersize")
    if fetch is not None:
        fetch = whole(fetch, "config.php: fetchbuffersize", 0, 2**31)
    return SiteConfig(
        value("lock_factory"), value("session_handler"), 100_000 if fetch is None else fetch,
        str(value("dbhandlesoptions")).lower() in ("true", "1"),
    )  # fmt: skip

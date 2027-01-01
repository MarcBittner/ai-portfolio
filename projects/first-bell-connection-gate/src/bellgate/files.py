"""Reads Kubernetes manifests, Terraform, a profile and a traffic export into one picture."""
from __future__ import annotations

import configparser
import csv
import io
import math
import re
import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import hcl2
import yaml

from .autoscaler import Hpa

MAX_FILES, MAX_BYTES, MAX_TF_BYTES = 40, 200_000, 20_000
MAX_REPLICAS = 300
MAX_EFFORT = 400_000  # pods times 15-second steps in one replay
RESERVED = 3  # superuser_reserved_connections, which Cloud SQL does not let you change
# Cloud SQL for PostgreSQL: default max_connections by instance memory in GB.
TIER_DEFAULTS = [(120, 1000), (60, 800), (30, 600), (15, 500), (7.5, 400), (6, 200), (3.75, 100)]
_hcl_lock = threading.Lock()


class Problem(Exception):
    pass


@dataclass
class Service:
    name: str
    file: str
    kind: str = "deployment"
    replicas: int = 1
    hpa: Hpa | None = None
    hpa_file: str = ""
    workers: int = 1
    pool: int = 0
    overflow: int = 0
    per_pod: int = 0
    pool_in_file: bool = False
    host: str = ""
    host_in_file: bool = False
    user: str = "default"
    dbname: str = "default"
    via: str | None = None
    cpu_request: float = 0.0
    cpu_limit: float = 0.0
    surge: str | int = "25%"
    unavailable: str | int = "25%"
    cpu_ms: float = 0.0
    db_ms: float = 0.0
    ready_seconds: int = 30
    session_features: list[str] = field(default_factory=list)
    run_minutes: int = 10
    deadline_seconds: int = 0
    parallelism: int = 1
    fires: list[int] = field(default_factory=list)

    @property
    def max_pods(self) -> int:
        if self.kind == "cronjob":
            return self.parallelism
        return self.hpa.max if self.hpa else self.replicas

    @property
    def direct(self) -> bool:
        return self.via is None


@dataclass
class Pooler:
    name: str
    file: str
    replicas: int
    pool_size: int
    mode: str
    max_clients: int
    surge: str | int
    unavailable: str | int
    ready_seconds: int = 10


@dataclass
class Database:
    name: str
    file: str
    max_connections: int
    explicit: bool
    tier: str
    tier_default: int | None
    other: int = 0
    restart_seconds: int = 60

    @property
    def usable(self) -> int:
        return max(0, self.max_connections - RESERVED - self.other)


@dataclass
class Repo:
    db: Database | None = None
    services: list[Service] = field(default_factory=list)
    poolers: list[Pooler] = field(default_factory=list)
    traffic: dict[str, list[tuple[int, float]]] = field(default_factory=dict)
    day: date | None = None
    start: int = 0
    end: int = 0
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def service(self, name: str) -> Service | None:
        return next((s for s in self.services if s.name == name), None)

    def pooler(self, name: str | None) -> Pooler | None:
        return next((p for p in self.poolers if p.name == name), None)


def number(value, what: str, low: float, high: float, whole: bool = True):
    if isinstance(value, bool) or value is None or isinstance(value, (dict, list)):
        raise Problem(f"{what} is not a number")
    try:
        n = float(str(value).strip())
    except ValueError:
        raise Problem(f"{what} is {str(value)[:40]!r}, not a number") from None
    if not math.isfinite(n) or (whole and n != int(n)):
        raise Problem(f"{what} must be a {'whole ' if whole else ''}number")
    if not low <= n <= high:
        raise Problem(f"{what} is {n:g}; this check reads {low:g} to {high:g}")
    return int(n) if whole else n


def table(value, what: str) -> dict:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise Problem(f"{what} should be a block of keys")
    return value


def rows(value, what: str) -> list[dict]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise Problem(f"{what} should be a list of blocks")
    return value


def dig(value, *keys: str) -> dict:
    for k in keys:
        value = table(value, k).get(k)
    return table(value, keys[-1])


def cpu(value, what: str) -> float:
    text = str(value).strip()
    milli = text.endswith("m")
    return number(text[:-1] if milli else text, what, 0.001, 1e6, whole=False) / (1000 if milli else 1)


def minute(text: str, what: str) -> int:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(text))
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise Problem(f"{what} is {str(text)[:20]!r}, not a time like 08:50")
    return int(m[1]) * 60 + int(m[2])


def load_yaml(text: str) -> list[dict]:
    # Nested merge keys can blow up to any size, so aliases are refused before anything is built.
    if any(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text, Loader=yaml.SafeLoader)):
        raise Problem("uses YAML aliases; paste the expanded file")
    docs = [d for d in yaml.safe_load_all(text) if d is not None]
    if not all(isinstance(d, dict) for d in docs):
        raise Problem("is not a Kubernetes manifest")
    return [d for doc in docs for d in (rows(doc.get("items"), "items") if doc.get("kind") == "List" else [doc])]


# --- schedules ---

NAMES = {n: i for i, n in enumerate(["sun", "mon", "tue", "wed", "thu", "fri", "sat"])}
MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11,
          "dec": 12}


def cron_field(text: str, low: int, high: int, names: dict[str, int]) -> set[int]:
    out: set[int] = set()
    for part in text.lower().split(","):
        span, _, step = part.partition("/")
        every = int(step) if step else 1
        if span == "*":
            a, b = low, high
        else:
            a, _, b = span.partition("-")
            a = names[a] if a in names else int(a)
            b = (names[b] if b in names else int(b)) if b else (high if step else a)
        if not (low <= a <= b <= high and every > 0):
            raise ValueError(part)
        out.update(range(a, b + 1, every))
    return out


def fires_on(schedule: str, zone: str, day: date, local_zone: str, start: int, end: int) -> list[int]:
    """Minutes of the school's local day, inside the window, at which the schedule fires."""
    parts = str(schedule).split()
    try:
        if len(parts) != 5:
            raise ValueError(schedule)
        mins, hours = cron_field(parts[0], 0, 59, {}), cron_field(parts[1], 0, 23, {})
        doms, months = cron_field(parts[2], 1, 31, {}), cron_field(parts[3], 1, 12, MONTHS)
        dows = {d % 7 for d in cron_field(parts[4], 0, 7, NAMES)}
    except (ValueError, KeyError):
        raise Problem(f"schedule {str(schedule)[:40]!r} is not a five-field cron line") from None
    here, there = zone_of(local_zone), zone_of(zone)
    midnight = datetime(day.year, day.month, day.day, tzinfo=here)
    out = []
    for m in range(start, end):
        t = (midnight + timedelta(minutes=m)).astimezone(there)
        dom, dow = t.day in doms, t.isoweekday() % 7 in dows
        # cron: when both day fields are restricted, either one is enough
        day_ok = (dom or dow) if parts[2] != "*" and parts[4] != "*" else (dom and dow)
        if t.minute in mins and t.hour in hours and t.month in months and day_ok:
            out.append(m)
    return out


def zone_of(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(str(name))
    except (KeyError, ValueError, OSError):
        raise Problem(f"time zone {str(name)[:40]!r} is not known") from None


# --- Terraform ---


def unquote(v):
    return v[1:-1] if isinstance(v, str) and len(v) > 1 and v[0] == v[-1] == '"' else v


def read_terraform(files: dict[str, str], repo: Repo) -> None:
    variables, found = {}, []
    for path, text in files.items():
        if len(text) > MAX_TF_BYTES:
            raise Problem(f"{path} is over {MAX_TF_BYTES // 1000} KB; paste only the database resource")
        try:
            with _hcl_lock:
                doc = hcl2.load(io.StringIO(text if text.endswith("\n") else text + "\n"))
        except RecursionError:
            raise Problem(f"{path} is nested too deeply") from None
        except Exception as e:  # noqa: BLE001  the parser raises many unrelated types on bad text
            line = getattr(e, "line", None)
            where = f" near line {line}" if isinstance(line, int) and line > 0 else ""
            raise Problem(f"{path} is not valid Terraform{where}") from None
        for block in doc.get("variable", []):
            for name, body in block.items():
                if isinstance(body, dict) and "default" in body:
                    variables[unquote(name)] = unquote(body["default"])
        for block in doc.get("resource", []):
            for kind, named in block.items():
                if unquote(kind) == "google_sql_database_instance":
                    found += [(path, unquote(n), b) for n, b in named.items() if isinstance(b, dict)]

    def value(v, what):
        v = unquote(v)
        m = re.fullmatch(r"\$\{\s*var\.([\w-]+)\s*\}", v) if isinstance(v, str) else None
        if m:
            if m[1] not in variables:
                raise Problem(f"{what} comes from var.{m[1]}, which has no default in these files")
            return variables[m[1]]
        if isinstance(v, str) and "${" in v:
            raise Problem(f"{what} is an expression; write the value")
        return v

    found = [f for f in found if "master_instance_name" not in f[2]]
    if not found:
        raise Problem("No google_sql_database_instance in the .tf files")
    if len(found) > 1:
        raise Problem("Two primary databases in the .tf files; check one at a time")
    path, label, body = found[0]
    settings = (body.get("settings") or [{}])[0]
    tier = str(value(settings.get("tier", ""), "tier"))
    m = re.search(r"-(\d+)-(\d+)$", tier)
    gb = int(m[2]) / 1024 if m and len(m[2]) < 8 else None
    default = next((n for low, n in TIER_DEFAULTS if gb >= low), 50) if gb else None
    flags = settings.get("database_flags") or []
    limit = None
    for flag in flags if isinstance(flags, list) else []:
        if value(flag.get("name"), "a flag name") == "max_connections":
            limit = number(value(flag.get("value"), "max_connections"), "max_connections", 14, 262143)
    if limit is None and default is None:
        raise Problem(f"{path} sets no max_connections, and the default for tier {tier[:40]!r} is not known here")
    repo.db = Database(str(value(body.get("name", label), "the instance name")), path,
                       default if limit is None else limit, limit is not None, tier, default)


# --- manifests ---


def environment(container: dict, maps: dict[str, dict]) -> tuple[dict[str, str], set[str]]:
    env, literal = {}, set()
    for src in rows(container.get("envFrom"), "envFrom"):
        env.update({k: str(v) for k, v in maps.get(dig(src, "configMapRef").get("name"), {}).items()})
    for e in rows(container.get("env"), "env"):
        name = str(e.get("name"))
        literal.discard(name)
        if "value" in e:
            env[name] = str(e["value"])
            literal.add(name)
        elif e.get("valueFrom") is not None:
            ref = dig(e, "valueFrom", "configMapKeyRef")
            env[name] = str(maps.get(ref.get("name"), {}).get(ref.get("key"), "")) or "<not in the files>"
    return env, literal


def read_hpa(doc: dict, name: str) -> tuple[str, Hpa]:
    spec = dig(doc, "spec")
    target = None
    others = []
    for m in rows(spec.get("metrics"), "metrics"):
        res = dig(m, "resource")
        if m.get("type") == "Resource" and res.get("name") == "cpu":
            target = dig(res, "target").get("averageUtilization", res.get("targetAverageUtilization"))
        else:
            others.append(str(m.get("type")))
    target = target or spec.get("targetCPUUtilizationPercentage")
    if target is None:
        raise Problem(f"autoscaler {name} has no CPU utilization target; this check replays only that metric")
    if others:
        raise Problem(f"autoscaler {name} also scales on {', '.join(others)[:60]}; this check replays only CPU")
    h = Hpa(number(spec.get("minReplicas", 1), f"minReplicas of {name}", 1, MAX_REPLICAS),
            number(spec.get("maxReplicas"), f"maxReplicas of {name}", 1, MAX_REPLICAS),
            number(target, f"CPU target of {name}", 1, 1000) / 100)
    if h.max < h.min:
        raise Problem(f"maxReplicas of {name} is below minReplicas")
    for way in ("Up", "Down"):
        rule = dig(spec, "behavior", f"scale{way}") if spec.get("behavior") else {}
        key = way.lower()
        if "stabilizationWindowSeconds" in rule:
            setattr(h, f"{key}_window", number(rule["stabilizationWindowSeconds"], f"stabilization of {name}", 0, 3600))
        if rule.get("policies") is not None:
            policies = []
            for p in rows(rule["policies"], "policies"):
                if p.get("type") not in ("Pods", "Percent"):
                    raise Problem(f"autoscaler {name} has an unknown policy type")
                policies.append((p["type"], number(p.get("value"), f"policy of {name}", 1, 10000),
                                 number(p.get("periodSeconds"), f"policy period of {name}", 1, 1800)))
            setattr(h, key, policies)
        select = rule.get("selectPolicy", "Max")
        if select not in ("Max", "Min", "Disabled"):
            raise Problem(f"selectPolicy of {name} must be Max, Min or Disabled")
        setattr(h, f"{key}_select", select)
    return str(dig(spec, "scaleTargetRef").get("name")), h


def read_workload(doc: dict, path: str, maps: dict, profile: dict, repo: Repo, zone: str) -> Service | None:
    name = str(dig(doc, "metadata").get("name") or "")
    kind = doc.get("kind")
    spec = dig(doc, "spec")
    pod = dig(spec, "jobTemplate", "spec", "template", "spec") if kind == "CronJob" else dig(spec, "template", "spec")
    known = table(profile.get(name), f"profile of {name}")
    s = Service(name, path, "cronjob" if kind == "CronJob" else "deployment")
    clients = 0
    for c in rows(pod.get("containers"), f"containers of {name}"):
        env, literal = environment(c, maps)
        res = dig(c, "resources")
        request, limit = dig(res, "requests").get("cpu"), dig(res, "limits").get("cpu")
        request = limit if request is None else request
        if request is not None:
            s.cpu_request += cpu(request, f"CPU request of {name}")
            s.cpu_limit += cpu(request if limit is None else limit, f"CPU limit of {name}")
            if limit is None and name in repo.traffic:
                repo.notes.append(f"{name} has no CPU limit. The replay lets a pod use no more than its request.")
        host = env.get("DB_HOST")
        if not host:
            continue
        clients += 1
        if clients > 1:
            raise Problem(f"{name} has two containers with DB_HOST; this check reads one")
        s.host, s.host_in_file = host.split(":")[0].split(".")[0], "DB_HOST" in literal
        s.user, s.dbname = env.get("DB_USER", "default"), env.get("DB_NAME", "default")
        if "connections_per_pod" in known:
            s.per_pod = number(known["connections_per_pod"], f"connections_per_pod of {name}", 1, 5000)
            continue
        if "DB_POOL_SIZE" not in env:
            raise Problem(f"{name} has no DB_POOL_SIZE; add it, or connections_per_pod in profile.yaml")
        s.pool = number(env["DB_POOL_SIZE"], f"DB_POOL_SIZE of {name}", 1, 1000)
        s.overflow = number(env.get("DB_MAX_OVERFLOW", 0), f"DB_MAX_OVERFLOW of {name}", 0, 1000)
        s.workers = number(env.get("WORKERS", env.get("WEB_CONCURRENCY", 1)), f"WORKERS of {name}", 1, 256)
        s.pool_in_file = "DB_POOL_SIZE" in literal
        s.per_pod = s.workers * (s.pool + s.overflow)
    if not clients:
        return None
    if kind in ("StatefulSet", "DaemonSet"):
        raise Problem(f"{name} is a {kind}; this check reads Deployments and CronJobs")
    features = known.get("session_features") or []
    s.session_features = [str(f) for f in features] if isinstance(features, list) else [str(features)]
    s.ready_seconds = number(known.get("ready_seconds", 30), f"ready_seconds of {name}", 0, 1800)
    if kind == "CronJob":
        job = dig(spec, "jobTemplate", "spec")
        s.parallelism = number(job.get("parallelism", 1), f"parallelism of {name}", 1, 100)
        s.run_minutes = number(known.get("run_minutes", 10), f"run_minutes of {name}", 1, 1440)
        s.deadline_seconds = number(job.get("activeDeadlineSeconds") or 0, f"activeDeadlineSeconds of {name}", 0, 1e6)
        if repo.day and not spec.get("suspend"):
            if "timeZone" not in spec:
                repo.notes.append(f"{name} has no timeZone. Its schedule is read as UTC, as the cluster does.")
            s.fires = fires_on(spec.get("schedule"), spec.get("timeZone", "UTC"), repo.day, zone, repo.start, repo.end)
        return s
    s.replicas = number(spec.get("replicas", 1), f"replicas of {name}", 0, MAX_REPLICAS)
    strategy = dig(spec, "strategy")
    if strategy.get("type") == "Recreate":
        s.surge, s.unavailable = 0, "100%"
    rolling = dig(strategy, "rollingUpdate")
    s.surge = percent(rolling.get("maxSurge", s.surge), f"maxSurge of {name}")
    s.unavailable = percent(rolling.get("maxUnavailable", s.unavailable), f"maxUnavailable of {name}")
    if name in repo.traffic:
        for key in ("cpu_ms_per_request", "db_ms_per_request"):
            if key not in known:
                raise Problem(f"{name} has traffic but no {key} in profile.yaml")
        s.cpu_ms = number(known["cpu_ms_per_request"], f"cpu_ms_per_request of {name}", 0.001, 60000, False)
        s.db_ms = number(known["db_ms_per_request"], f"db_ms_per_request of {name}", 0.001, 60000, False)
        if not s.cpu_request:
            raise Problem(f"{name} has no CPU request, so the autoscaler cannot compute a percentage")
    return s


def percent(value, what: str) -> str | int:
    text = str(value).strip()
    if text.endswith("%"):
        return f"{number(text[:-1], what, 0, 100)}%"
    return number(value, what, 0, MAX_REPLICAS)


def read_pooler(name: str, ini: str, path: str, dep: dict | None) -> Pooler:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read_string(ini)
    except configparser.Error:
        raise Problem(f"pgbouncer.ini in {path} cannot be read") from None
    conf = dict(parser["pgbouncer"]) if parser.has_section("pgbouncer") else {}
    if dep is None:
        raise Problem(f"{path} has a pgbouncer.ini but no Deployment uses that ConfigMap")
    spec = dig(dep, "spec")
    rolling = dig(spec, "strategy", "rollingUpdate") if spec.get("strategy") else {}
    size = number(conf.get("default_pool_size", 20), "default_pool_size", 1, 5000)
    size += number(conf.get("reserve_pool_size", 0), "reserve_pool_size", 0, 5000)
    mode = conf.get("pool_mode", "session").strip()
    if mode not in ("session", "transaction", "statement"):
        raise Problem(f"pool_mode {mode[:20]!r} is not session, transaction or statement")
    return Pooler(name, path, number(spec.get("replicas", 1), f"replicas of {name}", 1, MAX_REPLICAS), size, mode,
                  number(conf.get("max_client_conn", 100), "max_client_conn", 1, 1e6),
                  percent(rolling.get("maxSurge", "25%"), f"maxSurge of {name}"),
                  percent(rolling.get("maxUnavailable", "25%"), f"maxUnavailable of {name}"))


def read_traffic(text: str, path: str, repo: Repo) -> None:
    lines = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    if len(lines) < 3 or lines[0][0].strip().lower() != "time":
        raise Problem(f"{path} needs a header 'time,<service>' and two or more rows")
    if len(lines) > 2000:
        raise Problem(f"{path} has over 2,000 rows")
    names = [c.strip() for c in lines[0][1:]]
    times = []
    for n, line in enumerate(lines[1:], 2):
        if len(line) != len(names) + 1:
            raise Problem(f"{path} row {n} has {len(line)} columns, the header has {len(names) + 1}")
        t = minute(line[0], f"{path} row {n}")
        if times and t <= times[-1]:
            raise Problem(f"{path} row {n}: times must rise")
        times.append(t)
        for name, cell in zip(names, line[1:], strict=True):
            value = number(cell, f"{path} row {n}, {name}", 0, 1e7, whole=False)
            repo.traffic.setdefault(name, []).append((t, value))
    repo.start, repo.end = times[0], times[-1]
    if not 10 <= repo.end - repo.start <= 360:
        raise Problem(f"{path} must cover 10 minutes to 6 hours")


def read_repo(files: dict[str, str]) -> Repo:
    """Never raises on bad content: what cannot be read is listed in `problems`."""
    repo = Repo()

    def attempt(fn, *args):
        try:
            return fn(*args)
        except Problem as e:
            repo.problems.append(str(e))
        except RecursionError:
            repo.problems.append("A file is nested too deeply")
        return None

    docs, tf, profile, traffic = [], {}, None, []
    for path, text in files.items():
        if path.endswith(".tf"):
            tf[path] = text
        elif path.endswith(".csv"):
            traffic.append(path)
        elif path.endswith((".yaml", ".yml")):
            try:
                loaded = load_yaml(text)
            except Problem as e:
                repo.problems.append(f"{path}: {e}")
                continue
            except (yaml.YAMLError, ValueError, RecursionError) as e:
                mark = getattr(e, "problem_mark", None)
                hint = ". Render the Helm chart first" if "{{" in text else ""
                repo.problems.append(f"{path} is not valid YAML{f' at line {mark.line + 1}' if mark else ''}{hint}")
                continue
            if any("services" in d and "kind" not in d for d in loaded):
                profile = loaded[0]
            else:
                docs += [(path, d) for d in loaded]
        else:
            repo.notes.append(f"{path} was not read: only .yaml, .yml, .tf and .csv are.")
    attempt(read_terraform, tf, repo)
    if len(traffic) == 1:
        attempt(read_traffic, files[traffic[0]], traffic[0], repo)
    else:
        repo.problems.append("One .csv with the requests per second of a school morning is needed")
    if profile is None:
        repo.problems.append("No profile.yaml with a 'services' block (day, timezone, times per request)")
        profile = {}
    zone = str(profile.get("timezone", "UTC"))

    def read_profile():
        day = profile.get("day")
        repo.day = day if isinstance(day, date) else date.fromisoformat(str(day))
        zone_of(zone)
        if repo.db:
            d = table(profile.get("database"), "database in profile.yaml")
            repo.db.other = number(d.get("other_sessions", 0), "other_sessions", 0, 100000)
            repo.db.restart_seconds = number(d.get("restart_seconds", 60), "restart_seconds", 0, 3600)
    if profile:
        try:
            attempt(read_profile)
        except (ValueError, OverflowError):
            repo.problems.append("day in profile.yaml must be a date like 2027-01-11")
    known = attempt(table, profile.get("services"), "services in profile.yaml") or {}
    maps = {}
    for _, d in docs:
        if d.get("kind") == "ConfigMap":
            data = attempt(lambda d=d: (dig(d, "metadata").get("name"), dig(d, "data")))
            if data:
                maps[data[0]] = data[1]
    seen = set()
    for path, d in docs:
        if d.get("kind") in ("Deployment", "CronJob", "StatefulSet", "DaemonSet"):
            s = attempt(read_workload, d, path, maps, known, repo, zone)
            if s and s.name in seen:
                repo.problems.append(f"{s.name} is in two files")
            elif s:
                seen.add(s.name)
                repo.services.append(s)
    for path, d in docs:
        if d.get("kind") == "HorizontalPodAutoscaler":
            got = attempt(lambda d=d: read_hpa(d, str(dig(d, "metadata").get("name"))))
            s = repo.service(got[0]) if got else None
            if s:
                s.hpa, s.hpa_file = got[1], path
                if s.name not in repo.traffic:
                    repo.problems.append(f"{s.name} has an autoscaler but no column in the traffic .csv")
            elif got:
                repo.notes.append(f"The autoscaler for {got[0]} has no database client in these files.")
    attempt(read_poolers, docs, maps, repo)
    link(repo)
    return repo


def read_poolers(docs: list, maps: dict, repo: Repo) -> None:
    for name, data in maps.items():
        ini = data.get("pgbouncer.ini")
        if ini is None:
            continue
        owner = next(((p, d) for p, d in docs if d.get("kind") == "Deployment" and any(
            dig(v, "configMap").get("name") == name
            for v in rows(dig(d, "spec", "template", "spec").get("volumes"), "volumes"))), (None, None))
        path = owner[0] or "a ConfigMap"
        repo.poolers.append(read_pooler(str(dig(owner[1] or {}, "metadata").get("name")), str(ini), path, owner[1]))


def link(repo: Repo) -> None:
    for s in repo.services:
        if repo.pooler(s.host):
            s.via = s.host
        elif repo.db and s.host != repo.db.name:
            repo.problems.append(f"{s.name} connects to {s.host[:60]!r}, which is no database or pooler in these files")
    if repo.db and not repo.services:
        repo.problems.append("No Deployment or CronJob with DB_HOST: there is nothing to count")
    pods = sum(s.max_pods for s in repo.services) + sum(p.replicas for p in repo.poolers)
    steps = (repo.end - repo.start) * 4
    if pods * steps > MAX_EFFORT:
        repo.problems.append(f"{pods} pods over {steps // 4} minutes are more than this check replays. "
                             f"At {pods} pods the export may cover {MAX_EFFORT // pods // 4} minutes")
    for name in repo.traffic:
        if not repo.service(name):
            repo.problems.append(f"The traffic .csv has {name[:60]!r}, but no Deployment of that name uses the database")
    repo.services.sort(key=lambda s: s.name)

"""Reads the four files into a World. Anything it cannot use is refused with the file, the line and what to change."""
from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import hcl2
import yaml
from lark.exceptions import LarkError

from .model import (
    DEFAULT_RATES,
    SIGNALS,
    Cluster,
    Database,
    Floor,
    InputError,
    Lever,
    Policy,
    Rate,
    Service,
    Wave,
    World,
    clock,
)

FILES = ("kickoffs.csv", "workloads.yaml", "platform.tf", "policy.yaml")
NOTE = "surge.plan/"
MAX_BYTES = 60_000
LEVERS = ("autoscaling", "pause", "pool", "node-max", "db-connections", "quota")
CASUAL = {"America/New_York": "Eastern", "America/Chicago": "Central", "America/Denver": "Mountain",
          "America/Los_Angeles": "Pacific", "America/Phoenix": "Arizona", "America/Anchorage": "Alaska",
          "Pacific/Honolulu": "Hawaii"}


def number(file: str, where: str, value, low: float = 0, high: float = 1e9, line: int | None = None) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise InputError(file, f"{where} must be a number, not {value!r}", line) from None
    if not low <= n <= high:
        raise InputError(file, f"{where} must be between {low:g} and {high:g}, not {n:g}", line)
    return n


def whole(file: str, where: str, value, low: float = 0, high: float = 1e9, line: int | None = None) -> int:
    n = number(file, where, value, low, high, line)
    if n != int(n):
        raise InputError(file, f"{where} must be a whole number, not {n:g}", line)
    return int(n)


def zone(file: str, name, line: int | None = None) -> ZoneInfo:
    try:
        return ZoneInfo(str(name))
    except (KeyError, ValueError, OSError):
        raise InputError(file, f"unknown time zone {name!r}, use a name such as America/Chicago", line) from None


def mapping(file: str, where: str, value, line: int | None = None) -> dict:
    if not isinstance(value, dict):
        raise InputError(file, f"{where} is missing or is not a block of keys", line)
    return value


# --- YAML -----------------------------------------------------------------------------------------

def yaml_docs(file: str, text: str) -> list[tuple[int, dict]]:
    try:
        if any(isinstance(t, yaml.AliasToken) for t in yaml.scan(text, Loader=yaml.SafeLoader)):
            raise InputError(file, "YAML aliases (*name) are not supported, write the value out")
        lines = [n.start_mark.line + 1 if n else 1 for n in yaml.compose_all(text, Loader=yaml.SafeLoader)]
        docs = list(yaml.safe_load_all(text))
    except (yaml.YAMLError, ValueError, RecursionError) as e:
        mark = getattr(e, "problem_mark", None)
        raise InputError(file, f"not valid YAML: {getattr(e, 'problem', None) or e}",
                         mark.line + 1 if mark else None) from None
    return [(n, mapping(file, "this document", d, n)) for n, d in zip(lines, docs) if d is not None]


def read_policy(text: str) -> Policy:
    f = "policy.yaml"
    docs = yaml_docs(f, text)
    if len(docs) != 1:
        raise InputError(f, "expected one YAML document")
    d = docs[0][1]
    levers = {}
    given = mapping(f, "levers", d.get("levers"))
    for name in LEVERS:
        lv = mapping(f, f"levers.{name}", given.get(name))
        m = re.fullmatch(r"(\d{1,3}) (hours?|working days?)", str(lv.get("lead", "")))
        if not m or (int(m[1]) > (24 if m[2].startswith("hour") else 30)):
            raise InputError(f, f"levers.{name}.lead must read like '2 hours' (24 at most) or '3 working days' (30 at most)")
        hours = m[2].startswith("hour")
        levers[name] = Lever(str(lv.get("owner", "nobody named"))[:60], int(m[1]) if hours else 0, 0 if hours else int(m[1]))
    zone(f, d.get("time_zone"))
    share = mapping(f, "error_budget_share", d.get("error_budget_share", {}))
    pause = d.get("can_pause", [])
    if not isinstance(pause, list):
        raise InputError(f, "can_pause must be a list of priority classes")
    return Policy(
        time_zone=str(d["time_zone"]),
        freeze_hours=number(f, "change_freeze_hours_before_first_kickoff",
                            d.get("change_freeze_hours_before_first_kickoff"), 0, 72),
        headroom=number(f, "headroom_percent", d.get("headroom_percent"), 0, 100) / 100,
        usd_per_vcpu_hour=number(f, "usd_per_vcpu_hour", d.get("usd_per_vcpu_hour"), 0, 100),
        vcpu_elsewhere=whole(f, "vcpu_used_outside_cluster", d.get("vcpu_used_outside_cluster", 0)),
        vcpu_reserved_per_node=number(f, "vcpu_reserved_per_node", d.get("vcpu_reserved_per_node", 0), 0, 1.9),
        node_ready_s=whole(f, "node_ready_seconds", d.get("node_ready_seconds"), 0, 1800),
        db_reserved=whole(f, "db_connections_reserved", d.get("db_connections_reserved", 0)),
        spend_share={str(k): number(f, f"error_budget_share.{k}", v, 0, 1) for k, v in share.items()},
        pausable=tuple(str(x) for x in pause), levers=levers)


def cpu(where: str, value, line: int) -> int:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(m?)", str(value))
    if not m or not float(m[1]):
        raise InputError("workloads.yaml", f"{where} must be a CPU amount such as 500m or 2, not {value!r}", line)
    return round(float(m[1]) * (1 if m[2] else 1000)) or 1


def seconds(note: dict, where: str, line: int) -> int:
    return whole("workloads.yaml", f"{where}: {NOTE}ready-seconds", note.get(NOTE + "ready-seconds"), 0, 3600, line)


def cron_minute(where: str, text, day: date, line: int) -> int | None:
    """Minutes after midnight for a one-time or daily cron line, or None when it does not run on the event day."""
    m = re.fullmatch(r"(\d{1,2}) (\d{1,2}) (\*|\d{1,2}) (\*|\d{1,2}) (\*|[0-7])", str(text).strip())
    if not m or int(m[1]) > 59 or int(m[2]) > 23:
        raise InputError("workloads.yaml", f"{where}: only plain cron lines such as '30 17 5 11 *' are read, not {text!r}",
                         line)
    fits = (m[3] == "*" or int(m[3]) == day.day) and (m[4] == "*" or int(m[4]) == day.month) and (
        m[5] == "*" or int(m[5]) % 7 == day.isoweekday() % 7)
    return int(m[2]) * 60 + int(m[1]) if fits else None


def read_behavior(where: str, spec: dict, line: int) -> dict:
    f = "workloads.yaml"
    b = spec.get("behavior") or {}
    rise = mapping(f, f"{where}: scaleUp", b.get("scaleUp") or {}, line)
    fall = mapping(f, f"{where}: scaleDown", b.get("scaleDown") or {}, line)
    rates = DEFAULT_RATES
    if rise.get("policies"):
        found = []
        for p in rise["policies"]:
            if not isinstance(p, dict) or p.get("type") not in ("Pods", "Percent"):
                raise InputError(f, f"{where}: a scaleUp policy needs type Pods or Percent", line)
            found.append(Rate(p["type"], whole(f, f"{where}: policy value", p.get("value"), 1, 100_000, line),
                              whole(f, f"{where}: periodSeconds", p.get("periodSeconds"), 15, 1800, line)))
        rates = tuple(found)
    select = str(rise.get("selectPolicy", "Max"))
    if select not in ("Max", "Min", "Disabled"):
        raise InputError(f, f"{where}: selectPolicy must be Max, Min or Disabled", line)
    return {"rates": () if select == "Disabled" else rates, "select": select,
            "up_window": whole(f, f"{where}: scaleUp window", rise.get("stabilizationWindowSeconds", 0), 0, 3600, line),
            "down_window": whole(f, f"{where}: scaleDown window", fall.get("stabilizationWindowSeconds", 300), 0, 3600,
                                 line)}


def cpu_target(where: str, kind, name, value, line: int) -> float:
    if kind != "Utilization" or name != "cpu":
        raise InputError("workloads.yaml", f"{where}: only a CPU Utilization target can be played back", line)
    return number("workloads.yaml", f"{where}: CPU target", value, 1, 500, line) / 100


def read_scaler(doc: dict, line: int, day: date) -> tuple[str, dict]:
    f = "workloads.yaml"
    spec = mapping(f, "spec", doc.get("spec"), line)
    ref = mapping(f, "scaleTargetRef", spec.get("scaleTargetRef"), line)
    name = str(ref.get("name"))
    where = f"{doc['kind']} for {name}"
    if doc["kind"] == "HorizontalPodAutoscaler":
        metrics = spec.get("metrics") or []
        if not isinstance(metrics, list) or len(metrics) != 1 or not isinstance(metrics[0], dict) or \
                not isinstance(metrics[0].get("resource"), dict):
            raise InputError(f, f"{where}: exactly one metric of type Resource (cpu) can be played back", line)
        res = metrics[0]["resource"]
        t = mapping(f, f"{where}: target", res.get("target"), line)
        return name, {"scaler": "HPA", "min": whole(f, f"{where}: minReplicas", spec.get("minReplicas", 1), 1, 5000, line),
                      "max": whole(f, f"{where}: maxReplicas", spec.get("maxReplicas"), 1, 5000, line),
                      "target": cpu_target(where, t.get("type"), res.get("name"), t.get("averageUtilization"), line),
                      **read_behavior(where, spec, line)}
    out: dict = {"scaler": "KEDA", "target": None, "floors": ()}
    for t in spec.get("triggers") or []:
        t = mapping(f, f"{where}: trigger", t, line)
        meta = mapping(f, f"{where}: trigger metadata", t.get("metadata"), line)
        if t.get("type") == "cpu":
            out["target"] = cpu_target(where, t.get("metricType"), "cpu", meta.get("value"), line)
        elif t.get("type") == "cron":
            tz = zone(f, meta.get("timezone"), line)
            a, b = (cron_minute(where, meta.get(k), day, line) for k in ("start", "end"))
            if a is not None and b is not None:
                if b <= a:
                    raise InputError(f, f"{where}: a cron window must end later on the same day", line)
                out["floors"] += ((tz, a, b, whole(f, f"{where}: desiredReplicas", meta.get("desiredReplicas"), 1, 5000,
                                                   line)),)
        else:
            raise InputError(f, f"{where}: only cpu and cron triggers can be played back, not {t.get('type')!r}", line)
    if out["target"] is None:
        raise InputError(f, f"{where}: a cpu trigger is needed", line)
    advanced = spec.get("advanced") or {}
    config = advanced.get("horizontalPodAutoscalerConfig") or {} if isinstance(advanced, dict) else {}
    notes = (doc.get("metadata") or {}).get("annotations") or {}
    held = notes.get("autoscaling.keda.sh/paused-replicas")
    if held is not None and str(held) != "0":
        raise InputError(f, f"{where}: paused-replicas can only be 0 here", line)
    return name, out | {"min": whole(f, f"{where}: minReplicaCount", spec.get("minReplicaCount", 0), 1, 5000, line),
                        "max": whole(f, f"{where}: maxReplicaCount", spec.get("maxReplicaCount", 100), 1, 5000, line),
                        "paused": held is not None, **read_behavior(where, config, line)}


def read_services(text: str, day: date, tz: ZoneInfo) -> tuple[Service, ...]:
    f = "workloads.yaml"
    classes: dict[str, tuple[int, bool]] = {}
    scalers: dict[str, tuple[int, dict]] = {}
    deployments: list[tuple[int, dict]] = []
    for line, doc in yaml_docs(f, text):
        kind = doc.get("kind")
        meta = mapping(f, "metadata", doc.get("metadata"), line)
        if kind == "PriorityClass":
            classes[str(meta.get("name"))] = (whole(f, "PriorityClass value", doc.get("value"), -2e9, 2e9, line),
                                              doc.get("preemptionPolicy", "PreemptLowerPriority") != "Never")
        elif kind in ("HorizontalPodAutoscaler", "ScaledObject"):
            name, spec = read_scaler(doc, line, day)
            if name in scalers:
                raise InputError(f, f"{name} has two autoscalers, they would fight over it", line)
            scalers[name] = (line, spec)
        elif kind == "Deployment":
            deployments.append((line, doc))
        else:
            raise InputError(f, f"kind {kind!r} is not read here: only Deployment, HorizontalPodAutoscaler, "
                                "ScaledObject and PriorityClass", line)
    if not 1 <= len(deployments) <= 25:
        raise InputError(f, f"expected 1 to 25 Deployments, found {len(deployments)}")
    out = []
    for line, doc in deployments:
        out.append(read_deployment(doc, line, classes, scalers.pop(str(doc["metadata"].get("name")), (0, {}))[1], day, tz))
    if scalers:
        name, (line, _) = next(iter(scalers.items()))
        raise InputError(f, f"an autoscaler points at {name}, but there is no Deployment with that name", line)
    if len({s.name for s in out}) != len(out):
        raise InputError(f, "two Deployments have the same name")
    return tuple(out)


def read_deployment(doc: dict, line: int, classes: dict, scaler: dict, day: date, tz: ZoneInfo) -> Service:
    f = "workloads.yaml"
    name = str(doc["metadata"].get("name"))
    note = doc["metadata"].get("annotations") or {}
    try:
        spec = doc["spec"]
        pod = spec["template"]["spec"]
        boxes = pod["containers"]
        requests = [cpu(f"{name}: CPU request", c["resources"]["requests"]["cpu"], line) for c in boxes]
        limits = [cpu(f"{name}: CPU limit", ((c["resources"].get("limits") or {}).get("cpu") or
                                            c["resources"]["requests"]["cpu"]), line) for c in boxes]
        env = {e["name"]: e.get("value") for c in boxes for e in c.get("env") or []}
    except (KeyError, TypeError, AttributeError):
        raise InputError(f, f"Deployment {name}: every container needs resources.requests.cpu", line) from None
    if not requests:
        raise InputError(f, f"Deployment {name} has no containers", line)
    signal = note.get(NOTE + "signal")
    if signal is not None and signal not in SIGNALS:
        raise InputError(f, f"{name}: {NOTE}signal must be one of {', '.join(SIGNALS)}, not {signal!r}", line)
    cls = str(pod.get("priorityClassName", "none"))
    if cls != "none" and cls not in classes:
        raise InputError(f, f"{name}: PriorityClass {cls} is not in the file", line)
    priority, preempts = classes.get(cls, (0, False))
    replicas = whole(f, f"{name}: replicas", spec.get("replicas", 1), 0, 5000, line)
    db = note.get(NOTE + "database")
    pool = needed = 0
    if db is not None:
        pool = whole(f, f"{name}: DB_POOL_SIZE", env.get("DB_POOL_SIZE"), 1, 10_000, line)
        needed = whole(f, f"{name}: {NOTE}db-pool-needed", note.get(NOTE + "db-pool-needed", pool), 1, 10_000, line)
    slo = note.get(NOTE + "slo")
    fields = {"min": max(1, replicas), "max": max(1, replicas), "target": 0.7, "scaler": "none"} | scaler
    if fields["min"] > fields["max"]:
        raise InputError(f, f"{name}: the minimum ({fields['min']}) is above the maximum ({fields['max']})", line)
    fields["paused"] = fields.get("paused", False) or ("replicas" in spec and replicas == 0)
    midnight = datetime.combine(day, datetime.min.time())
    fields["floors"] = tuple(
        Floor(*(minute_of(midnight.replace(hour=m // 60, minute=m % 60, tzinfo=z), day, tz) for m in (a, b)), n)
        for z, a, b, n in fields.get("floors", ()))
    return Service(
        name=name, cls=cls, priority=priority, preempts=preempts, signal=signal,
        per_pod=number(f, f"{name}: {NOTE}capacity-per-pod", note.get(NOTE + "capacity-per-pod"), 0.001, 1e9, line)
        if signal else 1.0,
        ready_s=seconds(note, name, line), cpu=sum(requests), burst=max(1.0, sum(limits) / sum(requests)),
        db=str(db) if db is not None else None, pool=pool, pool_needed=min(needed, pool),
        slo=number(f, f"{name}: {NOTE}slo", slo, 50, 99.999, line) if slo is not None else None,
        used_minutes=number(f, f"{name}: {NOTE}bad-minutes-used", note.get(NOTE + "bad-minutes-used", 0), 0, 40320, line),
        **fields)


# --- Terraform ------------------------------------------------------------------------------------

def bare(v):
    return v.strip('"') if isinstance(v, str) else v


def plain_int(where: str, value, line, low=0, high=1e6) -> int:
    f = "platform.tf"
    if isinstance(bare(value), str) and not re.fullmatch(r"\d+", bare(value)):
        raise InputError(f, f"{where} is {bare(value).strip('${}')}: write the number itself, variables are not resolved here", line)
    return whole(f, where, bare(value), low, high, line)


def first(v):
    return v[0] if isinstance(v, list) and v else v


def vcpus(where: str, size: str, line) -> int:
    m = re.fullmatch(r"(?:db\.)?[a-z0-9-]+\.(?:(\d*)xlarge|large)", size)
    if not m:
        raise InputError("platform.tf", f"{where}: cannot tell the vCPU count of {size!r}, use large or bigger", line)
    return 2 if size.endswith(".large") else 4 * int(m[1] or 1)


def read_platform(text: str) -> tuple[Cluster, tuple[Database, ...]]:
    f = "platform.tf"
    try:
        tree = hcl2.loads(text if text.endswith("\n") else text + "\n", with_meta=True)
    except (LarkError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as e:
        raise InputError(f, "not valid Terraform: " + (str(e).strip() or "?").splitlines()[0][:160], getattr(e, "line", None)) from None
    found: dict[str, dict[str, dict]] = {}
    for block in tree.get("resource", []):
        for kind, named in block.items():
            if isinstance(named, dict):
                for label, body in named.items():
                    if isinstance(body, dict):
                        found.setdefault(bare(kind), {})[bare(label)] = body
    groups = found.get("aws_eks_node_group", {})
    if len(groups) != 1:
        raise InputError(f, f"expected exactly one aws_eks_node_group, found {len(groups)}")
    name, g = next(iter(groups.items()))
    line = g.get("__start_line__")
    sizes = g.get("instance_types")
    size = str(bare(first(sizes)))
    scaling = first(g.get("scaling_config"))
    if not isinstance(scaling, dict) or not sizes:
        raise InputError(f, f"aws_eks_node_group.{name} needs instance_types and a scaling_config block", line)
    low = plain_int(f"aws_eks_node_group.{name} min_size", scaling.get("min_size"), line, 0, 1000)
    high = plain_int(f"aws_eks_node_group.{name} max_size", scaling.get("max_size"), line, 1, 5000)
    if low > high:
        raise InputError(f, f"aws_eks_node_group.{name}: min_size is above max_size", line)
    quotas = [q for q in found.get("aws_servicequotas_service_quota", {}).values()
              if bare(q.get("quota_code")) == "L-1216C47A"]
    if len(quotas) != 1:
        raise InputError(f, "expected one aws_servicequotas_service_quota with quota_code L-1216C47A (vCPU of standard "
                            "instances)")
    quota = plain_int("the vCPU quota value", quotas[0].get("value"), quotas[0].get("__start_line__"), 1)
    dbs = []
    for label, d in found.get("aws_db_instance", {}).items():
        line = d.get("__start_line__")
        _, p = parameter_group(found.get("aws_db_parameter_group", {}), str(d.get("parameter_group_name")))
        value = max_connections(p) if p else None
        if value is None:
            raise InputError(f, f"aws_db_instance.{label}: no parameter group here sets max_connections for it", line)
        cls = str(bare(d.get("instance_class")))
        gib = vcpus(f"aws_db_instance.{label}", cls, line) * (8 if re.match(r"db\.[rx]", cls) else 4)
        conns = plain_int(f"max_connections of {label}", value, line, 1, 100_000)
        # The provider's own default for this memory: DBInstanceClassMemory / 9531392, at most 5000.
        dbs.append(Database(label, conns, max(conns, min(5000, gib * 2**30 // 9531392))))
    return Cluster(name, size, vcpus(f"aws_eks_node_group.{name}", size, line), low, high, quota), tuple(dbs)


def parameter_group(groups: dict[str, dict], ref: str) -> tuple[str | None, dict | None]:
    m = re.search(r"aws_db_parameter_group\.([\w-]+)\.", ref)
    for label, g in groups.items():
        if (m and m[1] == label) or bare(g.get("name")) == bare(ref):
            return label, g
    return None, None


def max_connections(group: dict):
    for p in group.get("parameter") or []:
        if isinstance(p, dict) and bare(p.get("name")) == "max_connections":
            return p.get("value")
    return None


# --- kickoffs -------------------------------------------------------------------------------------

def minute_of(moment: datetime, day: date, tz: ZoneInfo) -> int:
    local = moment.astimezone(tz)
    return (local.date() - day).days * 1440 + local.hour * 60 + local.minute


def read_kickoffs(text: str, tz: ZoneInfo) -> tuple[date, tuple[Wave, ...]]:
    f = "kickoffs.csv"
    rows = csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff")))
    want = ["kickoff", "time_zone", "games", "viewers_per_game", "tickets_per_game"]
    if [h.strip() for h in rows.fieldnames or []] != want:
        raise InputError(f, "the first line must be " + ",".join(want), 1)
    rows.fieldnames = want
    found: list[tuple[datetime, str, int, int, int]] = []
    for r in rows:
        line = rows.line_num
        if None in r or None in r.values():
            raise InputError(f, "expected five values", line)
        z = zone(f, r["time_zone"].strip(), line)
        try:
            t = datetime.strptime(r["kickoff"].strip(), "%Y-%m-%d %H:%M").replace(tzinfo=z)
        except ValueError:
            raise InputError(f, f"kickoff must look like 2027-11-05 19:00, not {r['kickoff']!r}", line) from None
        games = whole(f, "games", r["games"], 0, 100_000, line)
        viewers, tickets = (games * number(f, k, r[k], 0, 1e6, line) for k in want[3:])
        local = f"{clock(t.hour * 60 + t.minute)} {CASUAL.get(str(z), str(z).split('/')[-1].replace('_', ' '))}"
        found.append((t, local, games, round(viewers), round(tickets)))
    if not 1 <= len(found) <= 60:
        raise InputError(f, f"expected 1 to 60 kickoff rows, found {len(found)}")
    if not any(x[2] for x in found):
        raise InputError(f, "there is no game in the list")
    day = min(x[0] for x in found).astimezone(tz).date()
    waves = tuple(sorted((Wave(minute_of(t, day, tz), label, g, v, k) for t, label, g, v, k in found if g),
                         key=lambda w: (w.at, w.label)))
    if waves[-1].at - waves[0].at > 10 * 60:
        raise InputError(f, "kickoffs must lie within ten hours of each other: plan one game day at a time")
    return day, waves


def read(files: dict[str, str]) -> World:
    for name in FILES:
        if not isinstance(files.get(name), str) or not files[name].strip():
            raise InputError(name, "the file is empty")
        if len(files[name].encode()) > MAX_BYTES:
            raise InputError(name, f"larger than {MAX_BYTES // 1000} kB")
    policy = read_policy(files["policy.yaml"])
    tz = ZoneInfo(policy.time_zone)
    day, waves = read_kickoffs(files["kickoffs.csv"], tz)
    services = read_services(files["workloads.yaml"], day, tz)
    if not any(s.signal for s in services):
        raise InputError("workloads.yaml", f"no Deployment has a {NOTE}signal annotation, so nothing follows the games")
    cluster, dbs = read_platform(files["platform.tf"])
    for s in services:
        if s.db and s.db not in {d.name for d in dbs}:
            raise InputError("workloads.yaml", f"{s.name} uses database {s.db}, but platform.tf has no aws_db_instance.{s.db}")
        if s.cpu > (cluster.node_vcpu - policy.vcpu_reserved_per_node) * 1000:
            raise InputError("workloads.yaml", f"{s.name} asks for more CPU than one {cluster.instance} node has")
    return World(day, waves, services, cluster, dbs, policy)

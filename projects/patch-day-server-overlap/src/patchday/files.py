"""Read the release plan, the Agones manifests and the Terraform file into one checked Plan."""

import datetime as dt
import math
import re
from dataclasses import dataclass, field

import hcl2
import yaml

LIMIT = 60_000
STEP = 5  # minutes
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
NAMES = {"release": "release.yaml", "fleets": "fleets.yaml", "cluster": "cluster.tf"}


class PlanError(ValueError):
    """Shown to the reader as it is."""


@dataclass
class Platform:
    name: str
    share: float
    live: int  # minutes after the window starts
    within: int  # minutes until the old client is refused


@dataclass
class Fleet:
    name: str
    version: str
    cpu_m: int
    memory_mi: float
    evictable: bool
    grace_minutes: float
    buffer: str | int
    low: int
    high: int
    namespace: str = "default"


@dataclass
class Plan:
    patch: str
    start: dt.datetime
    minutes: int
    old_version: str
    new_version: str
    compatible: bool
    match_players: int
    match_minutes: int
    by_hour: list
    returning: float
    platforms: list
    retire_at: int | None
    retire_how: str
    vcpu_limit: int
    vcpu_others: int
    node_price: float
    daemonset_m: int = 0
    old: Fleet = None
    new: Fleet = None
    vm_size: str = ""
    cores: int = 0
    vm_memory_gib: float = 0
    max_nodes: int = 0
    min_nodes: int = 0
    max_pods: int = 0
    drain_minutes: int = 30
    surge: str = "10%"  # extra nodes of an update, a count or a share of the pool
    pool: str = ""
    cluster: str = ""
    group: str = ""
    terraform: dict = field(default_factory=dict, repr=False)
    maintenance: list = field(default_factory=list)  # (start, end) minutes, only those inside the window

    def clock(self, minute):
        return self.start + dt.timedelta(minutes=minute)


def _text(text, key):
    name = NAMES[key]
    if not text.strip():
        raise PlanError(f"{name} is empty. Paste a file, or press Reset sample data.")
    if len(text) > LIMIT:
        raise PlanError(f"{name} has {len(text):,} characters. The limit is {LIMIT:,}.")
    depth = 0
    for ch in text:
        depth += (ch in "[{(") - (ch in "]})")
        if depth > 100:
            raise PlanError(f"{name}: nested too deeply to read.")
    return text


def _yaml(text, key):
    name = NAMES[key]
    _text(text, key)
    try:
        if any(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text, Loader=yaml.SafeLoader)):
            raise PlanError(f"{name}: YAML aliases are not read. Write the value out.")
        # Everything stays text here, so that 4.10 keeps its zero and 15:00 is not read as a number.
        return [d for d in yaml.load_all(text, Loader=yaml.BaseLoader) if d]
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise PlanError(f"{name}{f', line {mark.line + 1}' if mark else ''}: this is not valid YAML.") from e
    except RecursionError as e:
        raise PlanError(f"{name}: nested too deeply to read.") from e


def _get(node, path, name):
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            raise PlanError(f"{name}: `{path}` is missing.")
        node = node[part]
    return node


def _num(value, path, name, low, high, whole=False):
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise PlanError(f"{name}: `{path}` must be a number, not `{str(value)[:40]}`.") from None
    if not (low <= n <= high) or (whole and n != int(n)):
        kind = "a whole number" if whole else "a number"
        raise PlanError(f"{name}: `{path}` must be {kind} from {low:,} to {high:,}.")
    return int(n) if whole else n


def _time(value, path):
    raw = str(value).strip().replace("T", " ").removesuffix("Z").strip()
    for form in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(raw, form)
        except ValueError:
            continue
    raise PlanError(f"release.yaml: `{path}` must look like 2026-03-10 15:00 (UTC).")


def _release(text):
    name = "release.yaml"
    docs = _yaml(text, "release")
    d = docs[0] if docs else None
    if not isinstance(d, dict):
        raise PlanError(f"{name}: expected named fields such as `platforms`.")
    start = _time(_get(d, "window.start", name), "window.start")
    minutes = _num(_get(d, "window.hours", name), "window.hours", name, 6, 96, True) * 60

    def offset(value, path):
        m = int((_time(value, path) - start).total_seconds() // 60)
        if abs(m) > 60 * 24 * 30:
            raise PlanError(f"{name}: `{path}` is more than 30 days away from the window.")
        return m

    curve = _get(d, "playersByHour", name)
    if not isinstance(curve, list) or len(curve) != 24:
        raise PlanError(f"{name}: `playersByHour` needs 24 values, one per UTC hour.")
    raw = _get(d, "platforms", name)
    if not isinstance(raw, list) or not 1 <= len(raw) <= 8:
        raise PlanError(f"{name}: `platforms` needs 1 to 8 entries.")
    platforms = []
    for i, p in enumerate(raw):
        at = f"platforms[{i}]"
        platforms.append(Platform(
            str(_get(p, "name", name))[:40], _num(_get(p, "share", name), f"{at}.share", name, 0, 1),
            offset(_get(p, "live", name), f"{at}.live"),
            _num(p.get("updateWithinMinutes", "0"), f"{at}.updateWithinMinutes", name, 0, 10080, True)))
    if abs(sum(p.share for p in platforms) - 1) > 0.005:
        raise PlanError(f"{name}: the platform shares add up to {sum(p.share for p in platforms):.2f}. They must add up to 1.")
    retire = d.get("retireOldFleet") or {}
    how = str(retire.get("how", "scale-to-zero")) if isinstance(retire, dict) else ""
    if how not in ("scale-to-zero", "delete"):
        raise PlanError(f"{name}: `retireOldFleet.how` must be scale-to-zero or delete.")
    return Plan(
        patch=str(_get(d, "patch", name))[:40], start=start, minutes=minutes,
        old_version=str(_get(d, "builds.old.version", name)), new_version=str(_get(d, "builds.new.version", name)),
        compatible=_get(d, "builds.old.protocol", name) == _get(d, "builds.new.protocol", name),
        match_players=_num(_get(d, "match.players", name), "match.players", name, 1, 1000, True),
        match_minutes=_num(_get(d, "match.maxMinutes", name), "match.maxMinutes", name, 1, 720, True),
        by_hour=[_num(v, f"playersByHour[{i}]", name, 0, 10_000_000) for i, v in enumerate(curve)],
        returning=_num(d.get("returningPlayers", "1"), "returningPlayers", name, 0.1, 10),
        platforms=platforms, retire_at=offset(retire["at"], "retireOldFleet.at") if "at" in retire else None, retire_how=how,
        vcpu_limit=_num(_get(d, "azure.vcpuLimit", name), "azure.vcpuLimit", name, 1, 1_000_000, True),
        vcpu_others=_num(_get(d, "azure", name).get("vcpuUsedByOthers", "0"), "azure.vcpuUsedByOthers", name, 0, 1_000_000, True),
        node_price=_num(_get(d, "azure", name).get("nodeHourPrice", "0"), "azure.nodeHourPrice", name, 0, 1000),
        daemonset_m=_num(_get(d, "azure", name).get("daemonsetMilliCpu", "0"), "azure.daemonsetMilliCpu", name, 0, 8000, True))


def _cpu(v):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(m?)", str(v))
    if not m or float(m[1]) <= 0:
        raise PlanError(f"fleets.yaml: `{str(v)[:30]}` is not a CPU request such as 500m or 2.")
    return max(1, math.ceil(float(m[1]) * (1 if m[2] else 1000)))


def _memory(v):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(Ki|Mi|Gi|M|G)", str(v))
    if not m or float(m[1]) <= 0:
        raise PlanError(f"fleets.yaml: `{str(v)[:30]}` is not a memory request such as 900Mi or 2Gi.")
    return float(m[1]) * {"Ki": 1 / 1024, "Mi": 1, "Gi": 1024, "M": 1e6 / 2**20, "G": 1e9 / 2**20}[m[2]]


def _version_of(doc):
    meta, pod = doc.get("metadata") or {}, _get(doc, "spec.template.spec.template.spec", "fleets.yaml")
    label = (meta.get("labels") or {}).get("build")
    if label:
        return str(label)
    image = str((pod.get("containers") or [{}])[0].get("image", ""))
    return image.rsplit(":", 1)[-1]


def _fleet(doc, scalers):
    name = "fleets.yaml"
    own = str(_get(doc, "metadata.name", name))
    spec = _get(doc, "spec.template.spec", name)
    pod = _get(spec, "template.spec", name)
    cs = pod.get("containers")
    if not isinstance(cs, list) or not cs:
        raise PlanError(f"{name}: fleet {own} has no containers.")
    cpu = memory = 0
    for c in cs:
        requests = _get(c, "resources.requests", f"{name}, fleet {own}")
        cpu += _cpu(_get(requests, "cpu", f"{name}, fleet {own}"))
        memory += _memory(_get(requests, "memory", f"{name}, fleet {own}"))
    safe = str((spec.get("eviction") or {}).get("safe", "Never"))
    if safe not in ("Never", "OnUpgrade", "Always"):
        raise PlanError(f"{name}: `eviction.safe` of {own} must be Never, OnUpgrade or Always.")
    scaler = scalers.get(own)
    if scaler:
        b = _get(scaler, "spec.policy.buffer", name)
        size = str(_get(b, "bufferSize", name))
        if size.endswith("%"):
            _num(size[:-1], "bufferSize", name, 1, 99)
        else:
            size = _num(size, "bufferSize", name, 0, 1_000_000, True)
        low = _num(b.get("minReplicas", "0"), "minReplicas", name, 0, 1_000_000, True)
        high = _num(_get(b, "maxReplicas", name), "maxReplicas", name, 0, 1_000_000, True)
    else:
        low = high = _num(_get(doc, "spec.replicas", name), "spec.replicas", name, 0, 1_000_000, True)
        size = 0
    grace = _num(pod.get("terminationGracePeriodSeconds", "30"), "terminationGracePeriodSeconds", name, 0, 1_000_000)
    return Fleet(own, _version_of(doc), cpu, memory, safe != "Never", grace / 60, size, low, high,
                 str(doc["metadata"].get("namespace", "default")))


def _fleets(plan, text):
    docs = [d for d in _yaml(text, "fleets") if isinstance(d, dict)]
    scalers = {str(_get(d, "spec.fleetName", "fleets.yaml")): d for d in docs if d.get("kind") == "FleetAutoscaler"}
    found = [_fleet(d, scalers) for d in docs if d.get("kind") == "Fleet"]
    for side, version in (("old", plan.old_version), ("new", plan.new_version)):
        fleet = next((f for f in found if f.version == version), None)
        if fleet is None:
            raise PlanError(f"fleets.yaml: no Fleet for build {version}. Label it `build: \"{version}\"` or use that image tag.")
        setattr(plan, side, fleet)


def _first(v):
    return v[0] if isinstance(v, list) and v else (v if isinstance(v, dict) else None)


def _terraform(text):
    name = "cluster.tf"
    _text(text, "cluster")
    try:
        return hcl2.loads(text + "\n")
    except Exception as e:
        line = getattr(e, "line", None)
        raise PlanError(f"{name}{f', line {line}' if isinstance(line, int) and line > 0 else ''}: this is not valid Terraform.") from e


def _cluster(plan, raw):
    name = "cluster.tf"
    plan.terraform = raw
    res = [(t, n, b) for r in raw.get("resource", []) for t, named in r.items() for n, b in named.items()]
    pools = [(n, b) for t, n, b in res if t == "azurerm_kubernetes_cluster_node_pool"]
    if not pools:
        raise PlanError(f"{name}: no `azurerm_kubernetes_cluster_node_pool` was found.")
    _, pool = pools[0]
    plan.pool = str(pool.get("name", pools[0][0]))
    plan.vm_size = str(pool.get("vm_size", ""))
    m = re.fullmatch(r"(?:Standard_)?([DEF])(\d+)([a-z]*)_?v?\d*", plan.vm_size)
    if not m or not 2 <= int(m[2]) <= 96:
        raise PlanError(f"{name}: `vm_size` {plan.vm_size[:40] or 'is missing'}: only D, E and F sizes from 2 to 96 vCPU are known here.")
    plan.cores = int(m[2])
    plan.vm_memory_gib = plan.cores * {"F": 2, "D": 4, "E": 8}[m[1]]
    fixed = pool.get("node_count")
    plan.max_nodes = _num(pool.get("max_count", fixed), "max_count", name, 1, 1000, True)
    plan.min_nodes = _num(pool.get("min_count", fixed if "max_count" not in pool else 0), "min_count", name, 0, 1000, True)
    plan.max_pods = _num(pool.get("max_pods", 30), "max_pods", name, 10, 250, True)
    up = _first(pool.get("upgrade_settings")) or {}
    # Azure's own default is 30 minutes.
    plan.drain_minutes = _num(up.get("drain_timeout_in_minutes", 30), "drain_timeout_in_minutes", name, 5, 1440, True)
    plan.surge = str(up.get("max_surge", "10%"))
    share = plan.surge.endswith("%")
    _num(plan.surge.removesuffix("%"), "max_surge", name, 1, 100 if share else 1000, True)
    cluster = next((b for t, _, b in res if t == "azurerm_kubernetes_cluster"), None)
    if cluster:
        plan.cluster, plan.group = str(cluster.get("name", "")), str(cluster.get("resource_group_name", ""))
        if str(cluster.get("node_os_upgrade_channel", "NodeImage")) in ("NodeImage", "SecurityPatch"):
            plan.maintenance = _maintenance(plan, _first(cluster.get("maintenance_window_node_os")))


def _maintenance(plan, w):
    """Weekly and daily node update windows that touch the plan's window."""
    name = "cluster.tf"
    if not w:
        return []
    m = re.fullmatch(r"(\d\d):(\d\d)", str(w.get("start_time", "")))
    z = re.fullmatch(r"([+-])(\d\d):(\d\d)", str(w.get("utc_offset", "+00:00")))
    if not m or not z:
        raise PlanError(f"{name}: `start_time` must look like 02:00 and `utc_offset` like +00:00.")
    hours = _num(w.get("duration", 4), "duration", name, 4, 24, True)
    skew = (int(z[2]) * 60 + int(z[3])) * (1 if z[1] == "+" else -1)
    day, kind = str(w.get("day_of_week", "")).lower(), str(w.get("frequency", "")).lower()
    if kind not in ("weekly", "daily") or (kind == "weekly" and day not in DAYS):
        raise PlanError(f"{name}: only Daily and Weekly node update windows are read.")
    blocked = []
    for n in w.get("not_allowed") or []:
        blocked.append((_time(str(n.get("start")), "not_allowed.start"), _time(str(n.get("end")), "not_allowed.end")))
    out = []
    for i in range(-2, plan.minutes // 1440 + 3):
        local = dt.datetime.combine(plan.start.date() + dt.timedelta(days=i), dt.time(int(m[1]) % 24, int(m[2]) % 60))
        if kind == "weekly" and local.weekday() != DAYS.index(day):
            continue
        begin = local - dt.timedelta(minutes=skew)
        a = int((begin - plan.start).total_seconds() // 60)
        b = a + hours * 60
        skipped = any(s <= begin < e for s, e in blocked)
        if b > 0 and a < plan.minutes and not skipped:
            out.append((a, b))
    return out


def load(files, terraform=None):
    """`terraform` is the parsed cluster file, when it is known. Parsing it is the slow part."""
    plan = _release(files["release"])
    _fleets(plan, files["fleets"])
    _cluster(plan, terraform or _terraform(files["cluster"]))
    return plan

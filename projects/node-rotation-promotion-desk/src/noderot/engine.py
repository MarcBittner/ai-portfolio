"""Deterministic model of a node rotation. Nothing here calls a model or a cluster."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

NODE_BOOT_SECONDS = 120


class Workload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    replicas: int = Field(ge=1, le=20)
    min_available: int = Field(ge=0, le=20)
    readiness_probe: bool = True
    start_seconds: int = Field(default=20, ge=1, le=600)
    cpu: int = Field(default=1, ge=1, le=16)
    zonal_volume: bool = False


class Rotation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_surge: int = Field(default=1, ge=0, le=1)
    surge_same_zone: bool = True


class Cluster(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cluster: str = Field(default="custom", max_length=60)
    nodes: int = Field(ge=2, le=12)
    node_cpu: int = Field(ge=2, le=64)
    rotation: Rotation = Rotation()
    workloads: dict[str, Workload] = Field(min_length=1, max_length=12)


def platform() -> dict:
    return yaml.safe_load((Path(__file__).parent / "envs" / "platform.yaml").read_text())


ENVIRONMENTS = ("staging", "production")


def base_cluster(env: str) -> Cluster:
    spec = platform()
    e = spec["environments"][env]
    workloads = copy.deepcopy(spec["workloads"])
    for name, override in e["overrides"].items():
        workloads[name].update(override)
    return Cluster(cluster=e["cluster"], nodes=e["nodes"], node_cpu=e["node_cpu"], rotation=e["rotation"], workloads=workloads)


@dataclass
class Finding:
    id: str
    target: str
    problem: str
    fix: str


def findings(c: Cluster) -> list[Finding]:
    out = []
    for name, w in c.workloads.items():
        if w.replicas == 1:
            out.append(Finding(f"single-replica:{name}", name, f"{name} runs 1 replica, so evicting its pod takes it down for {w.start_seconds}s.", "replicas: 2, minAvailable: 1"))
        elif w.min_available >= w.replicas:
            out.append(Finding(f"pdb-blocks-drain:{name}", name, f"{name} requires {w.min_available} of {w.replicas} pods available, so no pod can ever be evicted and the drain hangs.", f"minAvailable: {w.replicas - 1}"))
        if not w.readiness_probe:
            out.append(Finding(f"no-readiness-probe:{name}", name, f"{name} has no readiness probe, so traffic reaches a new pod during its {w.start_seconds}s warm-up.", "add readinessProbe"))
        if w.zonal_volume and not c.rotation.surge_same_zone:
            out.append(Finding(f"zone-pinned-volume:{name}", name, f"{name} has volumes tied to one zone, but the replacement node can start in any zone and the pod stays Pending.", "surge in the same zone as the node being replaced"))
    if c.rotation.max_surge == 0:
        out.append(Finding("no-surge:rotation", "rotation", "Old nodes are removed before new ones exist, so evicted pods wait for a node to boot.", "maxSurge: 1"))
    return out


def apply_fixes(c: Cluster, fixes: list[str]) -> Cluster:
    c = c.model_copy(deep=True)
    for fix in fixes:
        kind, _, target = fix.partition(":")
        w = c.workloads.get(target)
        if kind == "single-replica" and w:
            w.replicas, w.min_available = max(w.replicas, 2), 1
        elif kind == "pdb-blocks-drain" and w:
            w.min_available = min(w.min_available, w.replicas - 1)
        elif kind == "no-readiness-probe" and w:
            w.readiness_probe = True
        elif kind == "zone-pinned-volume":
            c.rotation.surge_same_zone = True
        elif kind == "no-surge":
            c.rotation.max_surge = 1
    return c


def known_fixes() -> list[str]:
    return sorted({f.id for env in ENVIRONMENTS for f in findings(base_cluster(env))})


@dataclass
class Pod:
    workload: str
    node: str
    volume_zone: str | None = None


@dataclass
class Node:
    name: str
    zone: str
    image: str
    cordoned: bool = False


@dataclass
class Result:
    completed: bool = True
    outage_seconds: dict[str, int] = field(default_factory=dict)
    error_seconds: dict[str, int] = field(default_factory=dict)
    elapsed_seconds: int = 0
    nodes_replaced: int = 0
    nodes_total: int = 0
    stuck_reason: str = ""
    events: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return self.completed and not self.outage_seconds and not self.error_seconds

    def as_dict(self) -> dict:
        return {**self.__dict__, "clean": self.clean}


class _Sim:
    def __init__(self, c: Cluster):
        self.c = c
        zones = platform()["zones"]
        old = platform()["images"]["current"]
        self.nodes = [Node(f"node-{i + 1}", zones[i % len(zones)], old) for i in range(c.nodes)]
        self.pods: list[Pod] = []
        self.pending: list[Pod] = []
        for name, w in c.workloads.items():
            for _ in range(w.replicas):
                pod = Pod(name, "")
                node = self.place(pod) or min(self.nodes, key=lambda n: self.load(n))
                pod.node = node.name
                if w.zonal_volume:
                    pod.volume_zone = node.zone
                self.pods.append(pod)

    def load(self, node: Node) -> int:
        return sum(self.c.workloads[p.workload].cpu for p in self.pods if p.node == node.name)

    def place(self, pod: Pod) -> Node | None:
        cpu = self.c.workloads[pod.workload].cpu
        fits = [n for n in self.nodes if not n.cordoned and self.load(n) + cpu <= self.c.node_cpu and pod.volume_zone in (None, n.zone)]
        if not fits:
            return None
        same = lambda n: sum(p.node == n.name and p.workload == pod.workload for p in self.pods)  # noqa: E731
        return min(fits, key=lambda n: (same(n), self.load(n), n.name))

    def ready(self, workload: str) -> int:
        return sum(p.workload == workload and bool(p.node) for p in self.pods)


def _add(d: dict[str, int], key: str, seconds: int) -> None:
    d[key] = d.get(key, 0) + seconds


def rotate(c: Cluster) -> Result:
    """Surge a node, cordon the old one, evict one pod at a time through the disruption budget."""
    sim, r = _Sim(c), Result(nodes_total=c.nodes)
    new_image = platform()["images"]["patched"]
    zones = platform()["zones"]
    for index, old in enumerate(list(sim.nodes)):
        zone = old.zone if c.rotation.surge_same_zone else zones[(zones.index(old.zone) + 1) % len(zones)]
        new = Node(f"new-{index + 1}", zone, new_image)
        if c.rotation.max_surge:
            sim.nodes.append(new)
            r.elapsed_seconds += NODE_BOOT_SECONDS
            r.events.append(f"surge {new.name} in zone {zone}")
        old.cordoned = True
        r.events.append(f"cordon {old.name} (zone {old.zone})")
        waiting: list[Pod] = []
        for pod in [p for p in sim.pods if p.node == old.name]:
            w = c.workloads[pod.workload]
            ready = sim.ready(pod.workload)
            if w.replicas > 1 and ready - 1 < w.min_available:
                r.completed = False
                r.stuck_reason = f"eviction of {pod.workload} refused: {ready} ready, budget requires {w.min_available}"
                r.events.append(f"STUCK {r.stuck_reason}")
                return r
            pod.node = ""
            alone = sim.ready(pod.workload) == 0
            target = sim.place(pod)
            if target:
                pod.node = target.name
                r.elapsed_seconds += w.start_seconds
                if alone:
                    _add(r.outage_seconds, pod.workload, w.start_seconds)
                    r.events.append(f"evict {pod.workload}: DOWN {w.start_seconds}s")
                elif not w.readiness_probe:
                    _add(r.error_seconds, pod.workload, w.start_seconds)
                    r.events.append(f"evict {pod.workload}: errors for {w.start_seconds}s while warming up")
                else:
                    r.events.append(f"evict {pod.workload}: ready on {target.name}")
            elif c.rotation.max_surge:
                r.completed = False
                r.stuck_reason = f"{pod.workload} is Pending: no node in zone {pod.volume_zone or 'any'} can take it"
                r.events.append(f"STUCK {r.stuck_reason}")
                if alone:
                    _add(r.outage_seconds, pod.workload, NODE_BOOT_SECONDS)
                return r
            else:
                waiting.append(pod)
        sim.nodes.remove(old)
        r.events.append(f"terminate {old.name}")
        if not c.rotation.max_surge:
            sim.nodes.append(new)
            r.elapsed_seconds += NODE_BOOT_SECONDS
            for pod in waiting:
                w = c.workloads[pod.workload]
                alone = sim.ready(pod.workload) == 0
                target = sim.place(pod)
                if not target:
                    r.completed = False
                    r.stuck_reason = f"{pod.workload} is Pending after {old.name} was removed"
                    return r
                pod.node = target.name
                if alone:
                    _add(r.outage_seconds, pod.workload, NODE_BOOT_SECONDS + w.start_seconds)
        r.nodes_replaced += 1
    return r


def naive(c: Cluster) -> Result:
    """The shortcut: force-drain node after node without waiting for replacements to become ready.

    Every original pod is deleted before any new node has booted, so each service waits for a node and then its own start-up.
    """
    sim, r = _Sim(c), Result(nodes_total=c.nodes)
    for old in sim.nodes:
        killed = sum(p.node == old.name for p in sim.pods)
        r.events.append(f"force-drain {old.name}: {killed} pods killed, not waiting for replacements")
        r.nodes_replaced += 1
    for name, w in c.workloads.items():
        r.outage_seconds[name] = NODE_BOOT_SECONDS + w.start_seconds
        r.events.append(f"{name}: no ready pod for {r.outage_seconds[name]}s")
    r.elapsed_seconds = NODE_BOOT_SECONDS + max(w.start_seconds for w in c.workloads.values())
    return r


def render_values(env: str, fixes: list[str], patched: bool) -> str:
    c = apply_fixes(base_cluster(env), fixes)
    images = platform()["images"]
    doc = {"environment": env, "nodeImage": images["patched" if patched else "current"],
           "rotation": {"maxSurge": c.rotation.max_surge, "surgeSameZone": c.rotation.surge_same_zone},
           "workloads": {n: {"replicas": w.replicas, "minAvailable": w.min_available, "readinessProbe": w.readiness_probe} for n, w in c.workloads.items()}}
    return yaml.safe_dump(doc, sort_keys=False)


def change_digest(fixes: list[str]) -> str:
    """One id for the whole change across both environments: what staging proved is what production gets."""
    body = json.dumps({env: render_values(env, sorted(set(fixes)), True) for env in ENVIRONMENTS}, sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:12]


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


def promotion_gate(fixes: list[str], staging_digest: str, author: str, approver: str, hand_edit: bool) -> tuple[list[Check], str]:
    digest = change_digest(fixes)
    staging = rotate(apply_fixes(base_cluster("staging"), fixes))
    prod_cluster = apply_fixes(base_cluster("production"), fixes)
    open_prod = findings(prod_cluster)
    prod = rotate(prod_cluster)
    approver, author = approver.strip(), author.strip()
    checks = [
        Check("Staging rotated this exact change", staging_digest == digest,
              f"change {digest}" if staging_digest == digest else (f"staging last rotated {staging_digest}, the change is now {digest}" if staging_digest else "staging has not been rotated yet")),
        Check("Staging rotation had no outage or errors", staging.clean, "clean" if staging.clean else (staging.stuck_reason or f"services affected: {', '.join(sorted({*staging.outage_seconds, *staging.error_seconds}))}")),
        Check("Production preflight is clear", not open_prod and prod.clean, "clear" if not open_prod and prod.clean else "; ".join(f.id for f in open_prod) or prod.stuck_reason),
        Check("Production matches Git (no drift)", not hand_edit,
              "live state equals envs/production/values.yaml" if not hand_edit else "upload-api was scaled by hand in the cluster; Argo CD shows OutOfSync"),
        Check("Approved by someone other than the author", bool(approver) and approver.lower() != author.lower(),
              f"approved by {approver}" if approver and approver.lower() != author.lower() else ("the author cannot approve their own change" if approver else "waiting for an approver")),
    ]
    return checks, digest

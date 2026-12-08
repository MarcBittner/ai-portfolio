"""Cluster objects, the fleet capacity pool and the reconciler (one step per tick, like a work queue worker)."""

from dataclasses import dataclass, field

SUPPORTED = ["1.29", "1.30", "1.31", "1.32"]
CP_HOSTS = 3
FLEET_TOTAL = 40
TENANT_QUOTA = 24
FINALIZERS = ["workloads.drain", "nodes.release", "controlplane.release", "snapshots.retain"]
MAX_BOOTSTRAP_RETRIES = 3


def minor(v: str) -> int:
    return int(v.split(".")[1])


@dataclass
class Node:
    id: str
    version: str
    state: str = "ready"


@dataclass
class Pool:
    name: str
    size: int
    min_ready: int
    nodes: list[Node] = field(default_factory=list)
    serving: bool = False

    def ready(self) -> int:
        return sum(n.state == "ready" for n in self.nodes)


@dataclass
class Cluster:
    tenant: str
    name: str
    env: str
    version: str
    pools: dict[str, Pool]
    protected: bool = False
    generation: int = 1
    observed: int = 0
    cp_version: str | None = None
    cp_hosts: int = 0
    deleting: bool = False
    finalizers: list[str] = field(default_factory=list)
    hosts_at_delete: int = 0
    retries: int = 0
    seq: int = 0
    condition: dict = field(default_factory=lambda: {"type": "Progressing", "status": "True",
                                                      "reason": "Pending", "message": "waiting for first reconcile"})

    def hosts(self) -> int:
        return self.cp_hosts + sum(len(p.nodes) for p in self.pools.values())

    def phase(self) -> str:
        if self.deleting:
            return "Deleting"
        if self.condition["status"] == "False":
            return "Blocked"
        if self.observed == self.generation:
            return "Running"
        return "Upgrading" if self.cp_version and self.cp_version != self.version else "Reconciling"

    def next_node_id(self) -> str:
        self.seq += 1
        return f"{self.name}-n{self.seq:02d}"


class World:
    def __init__(self) -> None:
        self.clusters: dict[tuple[str, str], Cluster] = {}
        self.reserved = 0
        self.faults: dict[str, int] = {}
        self.events: list[dict] = []
        self.audit: list[dict] = []
        self.proposals: dict[str, dict] = {}
        self.clock = 0

    def used(self) -> int:
        return sum(c.hosts() for c in self.clusters.values())

    def free(self) -> int:
        return FLEET_TOTAL - self.reserved - self.used()

    def tenant_hosts(self, tenant: str) -> int:
        return sum(c.hosts() for (t, _), c in self.clusters.items() if t == tenant)

    def get(self, tenant: str, name: str) -> Cluster | None:
        return self.clusters.get((tenant, name))

    def emit(self, c: Cluster | None, action: str, detail: str, level: str = "info") -> dict:
        self.clock += 1
        ev = {"seq": len(self.events) + 1, "cluster": c.name if c else "-", "tenant": c.tenant if c else "-",
              "action": action, "detail": detail, "level": level}
        self.events.append(ev)
        return ev

    def _block(self, c: Cluster, reason: str, message: str) -> dict | None:
        new = {"type": "Progressing", "status": "False", "reason": reason, "message": message}
        if c.condition == new:
            return None
        c.condition = new
        return self.emit(c, "blocked", f"{reason}: {message}", "warn")

    def _progress(self, c: Cluster, action: str, detail: str, level: str = "info") -> dict:
        c.condition = {"type": "Progressing", "status": "True", "reason": action, "message": detail}
        return self.emit(c, action, detail, level)

    def step(self, c: Cluster) -> tuple[bool, dict | None]:
        """One reconcile step. Returns (made_progress, event). (False, None) means settled or already blocked."""
        if c.deleting:
            return True, self._finalize(c)
        if c.cp_version is None:
            if self.free() < CP_HOSTS:
                return False, self._block(c, "CapacityUnavailable", f"control plane needs {CP_HOSTS} hosts, "
                                          f"fleet has {max(self.free(), 0)} free; nothing created")
            c.cp_hosts, c.cp_version = CP_HOSTS, c.version
            return True, self._progress(c, "controlplane.created", f"control plane {c.version} on {CP_HOSTS} hosts")
        if c.cp_version != c.version:
            c.cp_version = c.version
            return True, self._progress(c, "controlplane.upgraded", f"control plane now {c.version}; "
                                        "nodes still on the old version keep serving until replaced")
        for p in c.pools.values():
            done = self._reconcile_pool(c, p)
            if done is not None:
                return done
        c.retries = 0
        if c.observed != c.generation:
            c.observed = c.generation
            c.condition = {"type": "Ready", "status": "True", "reason": "Reconciled",
                           "message": f"generation {c.generation} observed, {c.hosts()} hosts"}
            return True, self.emit(c, "ready", c.condition["message"])
        return False, None

    def _add_node(self, c: Cluster, p: Pool, why: str) -> tuple[bool, dict | None]:
        if self.free() < 1:
            return False, self._block(c, "CapacityUnavailable", f"pool {p.name} needs a host for {why}; fleet has "
                                      "none free. Nothing was disrupted; waiting for capacity")
        if self.faults.get(c.name, 0) > 0:
            self.faults[c.name] -= 1
            c.retries += 1
            if c.retries >= MAX_BOOTSTRAP_RETRIES:
                self.faults[c.name] = 0
                return False, self._block(c, "BootstrapFailed", f"node bootstrap failed {c.retries} times in pool "
                                          f"{p.name}; stopped retrying, needs an operator")
            return True, self.emit(c, "node.bootstrap_failed", f"pool {p.name}: bootstrap failed, retry "
                                   f"{c.retries}/{MAX_BOOTSTRAP_RETRIES}", "warn")
        node = Node(c.next_node_id(), c.cp_version or c.version)
        p.nodes.append(node)
        if p.ready() >= p.min_ready:
            p.serving = True
        return True, self._progress(c, "node.joined", f"{node.id} joined pool {p.name} at {node.version} ({why})")

    def _reconcile_pool(self, c: Cluster, p: Pool) -> tuple[bool, dict | None] | None:
        cordoned = [n for n in p.nodes if n.state == "cordoned"]
        if cordoned:
            p.nodes.remove(cordoned[0])
            return True, self._progress(c, "node.removed", f"{cordoned[0].id} drained and returned to the fleet")
        if len(p.nodes) < p.size:
            stale = any(n.version != c.cp_version for n in p.nodes)
            return self._add_node(c, p, "replacement" if stale else "scale up")
        old = [n for n in p.nodes if n.version != c.cp_version]
        if old:
            target = old[0]
            if p.ready() - 1 < p.min_ready:
                if self.free() < 1:
                    return False, self._block(c, "UpgradeBlocked", f"pool {p.name} needs {p.min_ready} ready nodes "
                                              "and has no slack, so a surge node is required, but the fleet has no "
                                              "free host. Nothing was drained; waiting for capacity")
                node = Node(c.next_node_id(), c.cp_version or c.version)
                p.nodes.append(node)
                return True, self._progress(c, "node.surge", f"{node.id} added at {node.version} so {target.id} "
                                            f"can drain without dropping below {p.min_ready} ready")
            target.state = "cordoned"
            return True, self._progress(c, "node.cordoned", f"{target.id} cordoned, workloads rescheduled "
                                        f"({p.ready()} of {p.min_ready} required ready)")
        if len(p.nodes) > p.size:
            node = p.nodes.pop()
            return True, self._progress(c, "node.removed", f"{node.id} removed, pool {p.name} scaled to {p.size}")
        return None

    def _finalize(self, c: Cluster) -> dict:
        fin = c.finalizers[0]
        detail = {
            "workloads.drain": "all nodes cordoned, workloads evicted",
            "nodes.release": "node hosts returned to the fleet",
            "controlplane.release": f"{c.cp_hosts} control-plane hosts returned to the fleet",
            "snapshots.retain": "etcd snapshot kept for 7 days",
        }[fin]
        if fin == "workloads.drain":
            for p in c.pools.values():
                for n in p.nodes:
                    n.state = "cordoned"
        elif fin == "nodes.release":
            for p in c.pools.values():
                p.nodes.clear()
        elif fin == "controlplane.release":
            c.cp_hosts, c.cp_version = 0, None
        c.finalizers.pop(0)
        ev = self.emit(c, f"finalizer.{fin}", detail)
        if not c.finalizers:
            del self.clusters[(c.tenant, c.name)]
            self.emit(c, "deleted", f"{c.name} removed from the API")
        return ev

    def tick(self) -> list[dict]:
        out = []
        for key in sorted(self.clusters):
            c = self.clusters.get(key)
            if c is None:
                continue
            _, ev = self.step(c)
            if ev:
                out.append(ev)
        return out

    def settle(self, max_ticks: int = 80) -> dict:
        """Tick until nothing moves. `blocked` lists clusters waiting on something outside the controller."""
        events, ticks = [], 0
        while ticks < max_ticks:
            progressed = False
            for key in sorted(self.clusters):
                c = self.clusters.get(key)
                if c is None:
                    continue
                moved, ev = self.step(c)
                progressed = progressed or moved
                if ev:
                    events.append(ev)
            if not progressed:
                break
            ticks += 1
        blocked = sorted(c.name for c in self.clusters.values() if c.condition["status"] == "False")
        return {"events": events, "ticks": ticks, "blocked": blocked, "settled": ticks < max_ticks}

    def invariants(self) -> list[str]:
        bad = []
        if self.free() < 0:
            bad.append(f"fleet oversubscribed by {-self.free()} hosts")
        for c in self.clusters.values():
            if self.tenant_hosts(c.tenant) > TENANT_QUOTA and c.generation == c.observed:
                bad.append(f"tenant {c.tenant} over its host quota")
            for p in c.pools.values():
                if p.serving and not c.deleting and p.ready() < min(p.min_ready, p.size):
                    bad.append(f"{c.name}/{p.name}: {p.ready()} ready, {p.min_ready} required")
                for n in p.nodes:
                    if c.cp_version and minor(n.version) > minor(c.cp_version):
                        bad.append(f"{c.name}: node {n.id} newer than the control plane")
                    if c.cp_version and minor(c.cp_version) - minor(n.version) > 2:
                        bad.append(f"{c.name}: node {n.id} more than two minors behind")
            if c.deleting and "workloads.drain" in c.finalizers and c.hosts() < c.hosts_at_delete:
                bad.append(f"{c.name}: hosts released before workloads were drained")
        return bad


def provision(w: World, tenant: str, name: str, env: str, version: str, pools: dict[str, tuple[int, int]],
              protected: bool = False) -> Cluster:
    c = Cluster(tenant, name, env, version, {n: Pool(n, s, m) for n, (s, m) in pools.items()}, protected)
    w.clusters[(tenant, name)] = c
    return c


def seeded() -> World:
    w = World()
    provision(w, "team-research", "agents-prod", "prod", "1.30", {"workers": (6, 4), "builders": (3, 3)}, True)
    provision(w, "team-research", "agents-dev", "dev", "1.30", {"workers": (2, 1)})
    provision(w, "team-evals", "evals-prod", "prod", "1.31", {"runners": (8, 6)}, True)
    w.settle()
    for c in w.clusters.values():
        for p in c.pools.values():
            p.serving = True
    w.events.clear()
    w.clock = 0
    return w

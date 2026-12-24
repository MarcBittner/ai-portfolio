"""A clock that plays `kubectl drain`, patch, uncordon and wait, node by node, under the eviction rules.

The rules follow the Kubernetes disruption controller and eviction API; tests/test_real_cluster.py holds
them against drains recorded on a real control plane.
"""

import copy
import heapq
import math
from dataclasses import dataclass, field

from .cluster import TOPOLOGY, DumpError, Site, pod_requests
from .scheduler import choose, matches, pod_terms

RETRY = 5  # kubectl drain tries a refused eviction again after 5 s


class OpError(ValueError):
    pass


@dataclass
class Settings:
    patch_min: float = 12
    timeout_min: float = 10


@dataclass
class Step:
    node: str
    start: float
    state: str = "patched"
    drained: float | None = None
    back: float | None = None
    settled: float = 0
    problems: list = field(default_factory=list)
    log: list = field(default_factory=list)


class Node:
    def __init__(self, name, raw, capacity, ready):
        self.name, self.labels = name, raw["metadata"].get("labels") or {}
        self.taints = [t for t in raw["spec"].get("taints") or [] if t["key"] != "node.kubernetes.io/unschedulable"]
        self.cordoned, self.ready, self.capacity = bool(raw["spec"].get("unschedulable")), ready, capacity
        self.used, self.count = {}, 0


class Pod:
    def __init__(self, key, raw, site):
        self.key, self.ns, self.labels = key, raw["metadata"]["namespace"], raw["metadata"].get("labels") or {}
        self.spec, self.node = raw["spec"], raw["spec"].get("nodeName")
        self.owner = site.owner_of[key]
        self.kind = site.workloads[self.owner].kind if self.owner else ""
        self.mirror = "annotations" in raw["metadata"]
        self.requests = pod_requests(self.spec)
        self.grace = max(0, int(self.spec.get("terminationGracePeriodSeconds", 30)))
        self.host_ports = {(p["hostPort"], p.get("protocol", "TCP"))
                           for c in self.spec.get("containers", []) for p in c.get("ports", [])}
        claims = [v["persistentVolumeClaim"]["claimName"] for v in self.spec.get("volumes", []) if "persistentVolumeClaim" in v]
        self.keeps_apart = pod_terms(self, "podAntiAffinity")
        self.group = site.group(self)
        self.volume_rules = [site.pinned[f"{self.ns}/{c}"] for c in claims if f"{self.ns}/{c}" in site.pinned]
        ready = any(c["type"] == "Ready" and c["status"] == "True" for c in raw["status"]["conditions"])
        self.broken = not ready
        # Something the dump does not show keeps these waiting, so the rehearsal leaves them Pending.
        self.held = not ready and not self.node
        self.state = "ready" if ready else "unready" if self.node else "pending"
        self.message = ""

    @property
    def stays(self):
        """Pods a drain does not touch: static pods and DaemonSet pods."""
        return self.mirror or self.kind == "DaemonSet"


class Sim:
    def __init__(self, site: Site, settings: Settings, variant=0, keep_log=False):
        self.site, self.settings, self.variant = site, settings, variant
        self.t, self.seq, self.queue = 0.0, 0, []
        self.seed = 7919 * variant + 1
        self.log = [] if keep_log else None
        try:
            self.nodes = {n: Node(n, o, site.capacity[n], site.ready_node(n)) for n, o in site.nodes.items()}
            self.pods = {k: Pod(k, o, site) for k, o in site.raw_pods.items()
                         if o["status"].get("phase") not in ("Succeeded", "Failed") and "deletionTimestamp" not in o["metadata"]}
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            if isinstance(e, DumpError):
                raise
            raise DumpError(f"A pod or node has a field of the wrong shape ({type(e).__name__}).") from None
        self.budgets = {k: dict(o["spec"]) for k, o in site.budgets.items()}
        self.replicas = {k: w.replicas for k, w in site.workloads.items()}
        self.has_affinity = any((p.spec.get("affinity") or {}).get(k) for p in self.pods.values()
                                for k in ("podAffinity", "podAntiAffinity"))
        self.by_group, self.by_owner, self.budgets_of = {}, {}, {}
        for p in self.pods.values():
            self._index(p, p.group)
            if p.node:
                self._occupy(p, p.node)
        self.blocked, self.refusals, self.changed, self.drain_start = [], {}, False, 0.0
        self.at_drain, self.pinned_here, self.held_up = {}, set(), {}
        self._open_series()

    def clone(self):
        new = copy.copy(self)
        new.nodes = {}
        for k, n in self.nodes.items():
            new.nodes[k] = m = copy.copy(n)
            m.used = dict(n.used)
        new.pods = {k: copy.copy(p) for k, p in self.pods.items()}
        new.by_group, new.by_owner = dict(self.by_group), dict(self.by_owner)
        new.queue, new.budgets, new.replicas = list(self.queue), dict(self.budgets), dict(self.replicas)
        new.series = {k: list(v) for k, v in self.series.items()}
        new.wanted = dict(self.wanted)
        new.log = None if self.log is None else list(self.log)
        return new

    def dice(self):
        self.seed = (self.seed * 48271) % 2147483647
        return self.seed

    # Changes made before the window

    def apply(self, ops):
        for op in ops:
            getattr(self, f"_op_{op['op']}")(op)
        for p in [p for p in self.pods.values() if p.state == "pending" and not p.held]:
            self._place(p)
        for p in self.pods.values():
            if p.state == "starting":
                p.state = "ready"
        self.queue, self.budgets_of = [], {}
        self._open_series()

    def _open_series(self):
        self.series = {k: [(self.t, 0)] for k, w in self.site.workloads.items() if w.serves}
        for p in self.pods.values():
            if p.state == "ready" and p.owner in self.series:
                self.series[p.owner][0] = (self.t, self.series[p.owner][0][1] + 1)
        self.opened = {k: s[0][1] for k, s in self.series.items()}
        self.wanted = dict(self.opened)

    def _need(self, table, key, what):
        if key not in table:
            raise OpError(f"There is no {what} {key} in this cluster.")
        return table[key]

    def _op_scale(self, op):
        key, to = op["id"], op["to"]
        w = self._need(self.site.workloads, key, "workload")
        if w.kind not in ("Deployment", "StatefulSet", "ReplicaSet"):
            raise OpError(f"{key} is a {w.kind}; only Deployments, StatefulSets and ReplicaSets are scaled here.")
        mine = sorted((p for p in self.pods.values() if p.owner == key), key=lambda p: p.key)
        for p in mine[to:]:
            self._remove(p)
        if to > len(mine) and (w.kind == "StatefulSet" or not mine):
            raise OpError(f"{key} cannot be scaled up here: a new copy would need its own volume or a pod to copy from.")
        for i in range(len(mine), to):
            self._add(mine[0], f"{key}-extra-{i}", broken=False)
        self.replicas[key] = to

    def _op_budget(self, op):
        rule = self._need(self.budgets, op["name"], "budget")
        self.budgets[op["name"]] = {**{k: v for k, v in rule.items() if k != "minAvailable"},
                                    "maxUnavailable": op["max_unavailable"]}

    def _op_new_budget(self, op):
        self._need(self.site.workloads, op["id"], "workload")
        self.budgets[f"{op['id']}-window"] = {"minAvailable": op["min_available"], "selector": self.site.selector(op["id"])}

    def _op_repair(self, op):
        p = self._need(self.pods, op["pod"], "pod")
        if not p.node:
            raise OpError(f"{op['pod']} has no node, so there is nothing to repair in place.")
        p.broken, p.state = False, "ready"

    def _op_delete_pod(self, op):
        self._remove(self._need(self.pods, op["pod"], "pod"))

    # Pods and nodes

    def _occupy(self, p, name):
        p.node = name
        n = self.nodes.get(name)
        if n:
            n.count += 1
            for k, v in p.requests.items():
                n.used[k] = n.used.get(k, 0) + v

    def _free(self, p):
        n = self.nodes.get(p.node)
        if n:
            n.count -= 1
            for k, v in p.requests.items():
                n.used[k] -= v
        p.node = None

    def _add(self, like, key, broken):
        p = copy.copy(like)
        p.key, p.node, p.state, p.broken, p.message, p.held = key, None, "pending", broken, "", False
        self.pods[key] = p
        self._index(p, p.group)
        return p

    # Which pods look alike and which belong together, kept as tuples so that a clone can share them

    def _index(self, p, group):
        if p.key in self.by_group.get(p.group, ()):
            self.by_group[p.group] = tuple(k for k in self.by_group[p.group] if k != p.key)
        else:
            self.by_owner[p.owner] = (*self.by_owner.get(p.owner, ()), p.key)
        p.group = group
        self.by_group[group] = (*self.by_group.get(group, ()), p.key)

    def _remove(self, p):
        self._free(p)
        del self.pods[p.key]
        for table, k in ((self.by_group, p.group), (self.by_owner, p.owner)):
            table[k] = tuple(x for x in table[k] if x != p.key)
        return p

    def members(self, group):
        return [self.pods[k] for k in self.by_group.get(group, ())]

    def owned(self, owner):
        return [self.pods[k] for k in self.by_owner.get(owner, ())]

    def _place(self, p):
        node, p.message = choose(p, self)
        if node:
            self._occupy(p, node.name)
            p.labels = {k: node.labels.get(k, v) if k.startswith(TOPOLOGY) else v for k, v in p.labels.items()}
            self._index(p, self.site.group(p))
            p.state = "starting"
            self._push(self.t + self.site.workloads[p.owner].start, "ready", p.key)
            self._say(f"{p.key} starts on {node.name}")
        return bool(node)

    def _push(self, t, what, key):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, what, key))

    def _say(self, text, level="info"):
        if self.log is not None:
            self.log.append({"t": self.t, "text": text, "level": level})

    # Budgets, as the disruption controller computes them

    def budget_status(self, only=None):
        if only and only.group not in self.budgets_of:
            self.budgets_of[only.group] = [k for k in self.budgets if only.group in self._groups(k)]
        out = {}
        for key in self.budgets_of[only.group] if only else self.budgets:
            spec = self.budgets[key]
            mine = self._covered(key)
            scale = sum(self.replicas[o] for o in {p.owner for p in mine} if o)
            if "maxUnavailable" in spec:
                expected = scale
                desired = max(0, expected - _share(spec["maxUnavailable"], expected))
            elif isinstance(spec.get("minAvailable"), str):
                expected = scale
                desired = _share(spec["minAvailable"], expected)
            else:
                expected, desired = len(mine), int(spec.get("minAvailable", 0))
            healthy = sum(1 for p in mine if p.state == "ready")
            out[key] = (expected, desired, healthy, max(0, healthy - desired) if expected > 0 else 0)
        return out

    def _groups(self, budget):
        ns, selector = budget.split("/")[0], self.budgets[budget].get("selector")
        if selector is None:
            return ()
        by_ns = self.site.known.setdefault((id(selector), ns), [None])  # a list of its own, so its id is one of a kind
        return self.site.matching(by_ns, lambda p: p.ns == ns and matches(selector, p.labels))

    def _covered(self, budget):
        return sorted((p for g in self._groups(budget) for p in self.members(g)), key=lambda p: p.key)

    def _evict(self, p):
        """None when the pod may go, else (kind, budget, status) of the refusal."""
        if p.state in ("pending", "stopping"):
            return None
        found = self.budget_status(only=p)
        if len(found) > 1:
            return "two_budgets", sorted(found), None
        for key, status in found.items():
            _, desired, healthy, allowed = status
            if p.state != "ready" and (self.budgets[key].get("unhealthyPodEvictionPolicy") == "AlwaysAllow"
                                       or (healthy >= desired > 0)):
                return None
            if allowed <= 0:
                return "budget", key, status
        return None

    # The clock

    def _run(self, done, limit):
        self._schedule()
        while not done():
            if not self.queue or self.queue[0][0] > limit:
                self.t = max(self.t, limit) if math.isfinite(limit) else self.t
                return False
            self.t = self.queue[0][0]
            while self.queue and self.queue[0][0] == self.t:
                _, _, what, key = heapq.heappop(self.queue)
                self._event(what, key)
            self._schedule()
        return True

    def _event(self, what, key):
        if what == "retry":
            self._try_evictions()
            return
        self.changed = True
        if what == "gone":
            p = self._remove(self.pods[key])
            self._say(f"pod/{key.split('/')[1]} evicted")
            if p.kind not in ("ReplicaSet", "Deployment", "Job"):
                self._add(p, key, p.broken)
        elif key in self.pods and self.pods[key].state == "starting":
            p = self.pods[key]
            p.state = "unready" if p.broken else "ready"

    def _schedule(self):
        waiting = [p for p in self.pods.values() if p.state == "pending" and not p.held]
        for p in sorted(waiting, key=lambda p: (-(p.spec.get("priority") or 0), p.key)):
            before = p.message
            if not self._place(p) and p.message != before:
                self._say(f"{p.key} Pending: {p.message}", "warn")
            if p.message:
                self.held_up.setdefault(p.owner, p.message)
        counts = dict.fromkeys(self.series, 0)
        for p in self.pods.values():
            if p.state == "ready" and p.owner in counts:
                counts[p.owner] += 1
        for k, n in counts.items():
            last = self.series[k][-1]
            if last[1] != n:
                if last[0] == self.t:
                    self.series[k][-1] = (self.t, n)
                else:
                    self.series[k].append((self.t, n))
        if self.blocked and self.changed:
            self.changed = False
            ticks = math.ceil((self.t - self.drain_start) / RETRY)
            self._push(self.drain_start + ticks * RETRY, "retry", "")

    def _try_evictions(self):
        still = []
        for key in self.blocked:
            p = self.pods.get(key)
            if p is None:
                continue
            no = self._evict(p)
            if no:
                if key not in self.refusals:
                    text = ("This pod has more than one PodDisruptionBudget, which the eviction subresource does not support."
                            if no[0] == "two_budgets" else "Cannot evict pod as it would violate the pod's disruption budget.")
                    self._say(f'error when evicting pods/"{key.split("/")[1]}" -n "{p.ns}": {text}', "bad")
                self.refusals[key] = no
                if no[0] != "two_budgets":
                    still.append(key)
                continue
            self.refusals.pop(key, None)
            p.state = "stopping"
            self._push(self.t + p.grace, "gone", key)
            self._say(f"evicting pod {key}")
            if p.kind in ("ReplicaSet", "Deployment", "Job"):
                self.seq += 1
                self._add(p, f"{p.owner}-new-{self.seq}", p.broken)
        self.blocked = still

    def _quorum(self, node):
        members = [p for p in self.pods.values() if p.mirror and p.labels.get("component") == "etcd"]
        if len(members) < 2 or not any(p.node == node for p in members):
            return None
        well = sum(1 for p in members if p.node != node and p.state == "ready" and self.nodes[p.node].ready)
        need = len(members) // 2 + 1
        return None if well >= need else (len(members), well, need)

    def step(self, name, back_at=None, lost_at=None):
        """Drain one node, reboot it, uncordon it and wait until every service is back where it was."""
        node, step = self.nodes[name], Step(name, self.t)
        mark = 0 if self.log is None else len(self.log)
        down_before = {k: self.down(k) for k in self.series}
        self.held_up = {}
        self._drain(node, step, back_at, lost_at)
        if step.state in ("patched", "blocked"):
            self._settle(step)
        step.settled = self.t
        for k, before in down_before.items():
            seconds = self.down(k) - before
            if seconds > 0:
                step.problems.append({"kind": "down", "object": k, "seconds": round(seconds), **self._cause(k, name)})
        if self.log is not None:
            step.log = self.log[mark:]
        return step

    def _drain(self, node, step, back_at, lost_at):
        mine = [p for p in self.pods.values() if p.node == node.name and not p.stays]
        quorum = self._quorum(node.name)
        if quorum:
            step.state = "quorum"
            step.problems.append({"kind": "quorum", "object": node.name, "members": quorum[0], "well": quorum[1], "need": quorum[2]})
            return
        bare = sorted(p.key for p in mine if not p.owner)
        if bare:
            step.state = "refused"
            self._say("cannot delete Pods that declare no controller (use --force to override): " + ", ".join(bare), "bad")
            step.problems.append({"kind": "bare_pod", "object": bare[0], "pods": bare})
            return
        node.cordoned = True
        self._say(f"node/{node.name} cordoned")
        self.at_drain = {p.owner: sum(1 for q in mine if q.owner == p.owner and q.state == "ready") for p in mine}
        self.pinned_here = {p.owner for p in mine if p.volume_rules}
        self.refusals, self.changed, self.drain_start = {}, False, self.t
        self.blocked = sorted(p.key for p in mine)
        self._try_evictions()
        limit = self.t + self.settings.timeout_min * 60

        def finished():
            return not self.blocked and not any(p.state == "stopping" for p in self.pods.values())

        self._run(finished, limit)
        left = [k for k in self.refusals if k in self.pods]
        self.blocked = []
        slow = [p for p in self.pods.values() if p.state == "stopping" and p.node == node.name]
        if left or slow:
            groups = {}
            for k in left:
                kind, budget, status = self.refusals[k]
                groups.setdefault((kind, str(budget)), {"kind": kind, "object": budget if kind == "budget" else k,
                                                        "status": status, "budgets": budget, "pods": []})["pods"].append(k)
            for g in groups.values():
                if g["kind"] == "budget":
                    g["waiting"] = [{"pod": p.key, "broken": p.broken, "state": p.state, "message": p.message}
                                    for p in self._covered(g["object"]) if p.state in ("unready", "pending", "starting")]
            step.state = "blocked"
            step.problems += [{"kind": "slow_stop", "object": p.key, "seconds": p.grace, "pods": [p.key]} for p in slow]
            step.problems += groups.values()
            self._say(f'error: unable to drain node "{node.name}"; node/{node.name} uncordoned', "bad")
            node.cordoned = False
            return
        step.drained = self.t
        self._say(f"node/{node.name} drained, patch and reboot")
        self._ready_flag(node, False)
        if lost_at is not None:
            step.state = "lost"
            self._run(lambda: False, max(lost_at, self.t))
            self._say(f"{node.name} declared lost", "bad")
            self.wanted = {k: s[-1][1] for k, s in self.series.items()}
            return
        back = self.t + self.settings.patch_min * 60 if back_at is None else max(back_at, self.t)
        self._push(back, "back", "")
        self._run(lambda: self.t >= back, back)
        self._ready_flag(node, True)
        node.cordoned = False
        step.back = self.t
        self._say(f"{node.name} is Ready, node/{node.name} uncordoned")

    def _ready_flag(self, node, up):
        node.ready = up
        for p in self.pods.values():
            if p.stays and p.node == node.name and not p.broken:
                p.state = "ready" if up else "unready"

    def _settle(self, step):
        """The gate: no next node until each service has as many ready copies as when the window opened."""
        def level():
            return all(self.series[k][-1][1] >= n for k, n in self.wanted.items())

        if self._run(level, math.inf):
            self._say("every service is back at its number of ready copies")
            return
        for k, n in self.wanted.items():
            have = self.series[k][-1][1]
            if have < n:
                message = next((p.message for p in self.pods.values() if p.owner == k and p.state == "pending"), "")
                step.state = "stuck"
                step.problems.append({"kind": "stuck", "object": k, "have": have, "want": n, "message": message})
                self.wanted[k] = have

    def returned(self, name, at):
        """A node given up earlier comes back."""
        self.wanted = dict(self.opened)
        self._run(lambda: False, max(at, self.t))
        node, start = self.nodes[name], self.t
        self._ready_flag(node, True)
        node.cordoned = False
        self._say(f"{name} is Ready again, node/{name} uncordoned")
        step = Step(name, start, back=start, drained=start)
        self._settle(step)
        step.settled = self.t
        return step

    def down(self, key):
        """Seconds with no ready copy so far. A workload that was down before the window is not counted."""
        s = self.series[key]
        if self.opened[key] == 0:
            return 0
        ends = [t for t, _ in s[1:]] + [self.t]
        return sum(end - t for (t, n), end in zip(s, ends, strict=True) if n == 0)

    def _cause(self, key, node):
        message = self.held_up.get(key, "")
        if message and key in self.pinned_here:
            return {"cause": "pinned", "message": message}
        if message:
            return {"cause": "no_room", "message": message}
        return {"cause": "same_node" if self.at_drain.get(key, 0) > 1 else "single", "message": ""}


def _share(value, total):
    if isinstance(value, str):
        return math.ceil(int(value.removesuffix("%")) * total / 100)
    return int(value)

"""Plays an EKS node group change against the Kafka brokers on its nodes, event by event.

Times are seconds from the first drain. A broker counts as in sync once its whole backlog is gone.
"""
import itertools
import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace

import numpy as np

from .model import Cluster, Group, Params, Partition, Pdb

MAX_GROUPS_AT_ONCE = 10  # Terraform's default parallelism
ALL_ORDERS_UP_TO = 720
SAMPLED_ORDERS = 200
NEW_PDB = "kafka-brokers"
INF = math.inf
EPS = 1e-6


@dataclass
class Event:
    t: float
    kind: str  # evict, kill, ready, sync, fail, done
    broker: int | None = None
    group: str | None = None
    node: str | None = None
    ready: int = 0
    behind: dict[int, float] = field(default_factory=dict)  # MB still to fetch, by broker


@dataclass
class Failure:
    group: str
    node: str
    t: float
    waiting: list[int]


@dataclass
class Outage:
    topic: str
    refused_s: float = 0  # longest total of one partition
    longest_s: float = 0
    offline_s: float = 0
    refused_mb: float = 0
    partitions: int = 0
    first_t: float | None = None


@dataclass
class Result:
    order: tuple[str, ...]
    events: list[Event]
    spans: list[tuple[float, float, int, int]]  # from, to, brokers up, brokers in sync (bit masks)
    failed: list[Failure]
    stuck: list[int]
    never_started: list[str]
    never_in_sync: list[int]
    group_start: dict[str, float]
    group_end: dict[str, float]
    in_sync_at: float | None
    topics: dict[str, Outage] = field(default_factory=dict)
    refused_mb: float = 0

    @property
    def killed(self) -> list[int]:
        """Brokers that EKS ended because the drain ran out of time."""
        return sorted(e.broker for e in self.events if e.kind == "kill")


def apply_levers(cluster: Cluster, levers: frozenset[str]) -> Cluster:
    """The cluster as it would be with the chosen safeguards in place."""
    groups, partitions, brokers, pdbs = cluster.groups, cluster.partitions, cluster.brokers, cluster.pdbs
    if "one_node" in levers:
        groups = [replace(g, max_unavailable=1) for g in groups]
    if "no_force" in levers:
        groups = [replace(g, force=False) for g in groups]
    if "fix_topics" in levers:
        partitions = [new for _, new in topic_fixes(cluster)]
    if levers & {"add_pdb", "wait_isr"} and any(not b.pdbs for b in brokers):
        pdbs = [*pdbs, Pdb(NEW_PDB, "maxUnavailable", 1)]
        brokers = [b if b.pdbs else replace(b, pdbs=(NEW_PDB,)) for b in brokers]
    return replace(cluster, groups=groups, partitions=partitions, brokers=brokers, pdbs=pdbs)


def topic_fixes(cluster: Cluster) -> list[tuple[Partition, Partition]]:
    """Each partition with the copies and the minimum it needs to survive the loss of one broker."""
    load = broker_rates(cluster, cluster.partitions, 100)
    counts = Counter(p.topic for p in cluster.partitions)
    zone = {b.id: b.zone for b in cluster.brokers}
    out = []
    for p in cluster.partitions:
        if len(p.replicas) - 1 >= p.min_isr:
            out.append((p, p))
            continue
        copies = list(p.replicas)
        while len(copies) < min(3, len(cluster.brokers)):
            used = Counter(zone.get(r) for r in copies)
            pick = min((b for b in zone if b not in copies), key=lambda b: (used[zone[b]], load[b], b))
            copies.append(pick)
            load[pick] += cluster.rates.get(p.topic, 0) / counts[p.topic]
        added = tuple(copies[len(p.replicas):])
        new = replace(p, replicas=tuple(copies), isr=p.isr + added, min_isr=max(1, min(p.min_isr, len(copies) - 1)))
        out.append((p, new))
    return out


def broker_rates(cluster: Cluster, partitions: list[Partition], load_pct: float) -> dict[int, float]:
    """MB/s of new data each broker has to store, as leader or follower."""
    counts = Counter(p.topic for p in partitions)
    out = {b.id: 0.0 for b in cluster.brokers}
    for p in partitions:
        for r in p.replicas:
            out[r] = out.get(r, 0.0) + cluster.rates.get(p.topic, 0) / counts[p.topic] * load_pct / 100
    return out


def bits(cluster: Cluster) -> dict[int, int]:
    return {b.id: 1 << i for i, b in enumerate(cluster.brokers)}


class _Roll:
    def __init__(self, c: Cluster, params: Params, levers: frozenset[str], order: tuple[str, ...]):
        self.c, self.p, self.order = c, params, order
        self.gated, self.serial = "wait_isr" in levers, "serial" in levers
        self.rate = broker_rates(c, c.partitions, params.load_pct)
        self.broker = {b.id: b for b in c.brokers}
        self.bit = bits(c)
        self.pdb = {p.name: p for p in c.pdbs}
        self.members = defaultdict(list)
        for b in c.brokers:
            for name in b.pdbs:
                self.members[name].append(b.id)
        self.rank = {n: i for i, n in enumerate(order)}
        self.broken_at_start = any(len(p.isr) < len(p.replicas) for p in c.partitions)
        self.t = 0.0
        self.up = {b.id for b in c.brokers}
        self.behind = {b.id: 0.0 for b in c.brokers}
        self.back_at: dict[int, float] = {}
        self.gone_at: dict[int, float] = {}
        self.homeless: dict[int, str] = {}  # evicted, and waiting for a new node: broker -> group
        self.left = {g.name: [] for g in c.groups}  # nodes still to drain
        for b in sorted(c.moving, key=lambda b: self.rank.get(b.node, 0)):
            if b.node not in self.left[b.group]:
                self.left[b.group].append(b.node)
        self.active: dict[str, dict] = {}  # node -> drain in progress
        self.state = {g.name: "waiting" for g in c.groups}
        self.group_start: dict[str, float] = {}
        self.group_end: dict[str, float] = {}
        self.events: list[Event] = []
        self.failed: list[Failure] = []

    def run(self) -> Result:
        spans = []
        for _ in range(20_000):
            # A copy that catches up at the instant another broker leaves has rejoined first.
            spans.append((self.t, self.t, *self.masks()))
            self.act()
            nxt = self.next_time()
            up, sync = self.masks()
            if nxt == INF:
                spans.append((self.t, INF, up, sync))
                break
            spans.append((self.t, nxt, up, sync))
            self.advance(nxt)
        stuck = sorted(b.id for b in self.c.brokers if b.id not in self.up)
        never = sorted(b for b in self.up if self.behind[b] > EPS)
        quiet = self.t if not stuck and not never else None
        return Result(self.order, self.events, spans, self.failed, stuck,
                      [g for g, s in self.state.items() if s == "waiting"], never, self.group_start, self.group_end, quiet)

    def masks(self) -> tuple[int, int]:
        return (sum(self.bit[b] for b in self.up), sum(self.bit[b] for b in self.up if self.behind[b] <= EPS))

    def log(self, kind: str, **kw):
        behind = {b: mb for b, mb in self.behind.items() if mb > EPS and b in self.up}
        self.events.append(Event(self.t, kind, ready=len(self.up), behind=behind, **kw))

    def in_sync(self) -> bool:
        return not self.broken_at_start and len(self.up) == len(self.broker) and max(self.behind.values()) <= EPS

    def act(self):
        """Everything that happens at this instant, until nothing more can."""
        changed = True
        while changed:
            changed = self.finish_nodes() | self.start_groups() | self.pick_nodes() | self.evict()

    def start_groups(self) -> bool:
        changed = False
        for g in self.c.groups:
            running = [s for s in self.state.values() if s == "running"]
            if self.state[g.name] != "waiting" or len(running) >= MAX_GROUPS_AT_ONCE:
                continue
            if any(self.state.get(a, "done") != "done" for a in g.after):
                continue
            failed = "failed" in self.state.values()
            if self.serial and (running or failed or (self.gated and not self.in_sync())):
                break
            self.state[g.name], self.group_start[g.name], changed = "running", self.t, True
        return changed

    def pick_nodes(self) -> bool:
        changed = False
        for g in self.c.groups:
            if self.state[g.name] != "running":
                continue
            busy = sum(1 for d in self.active.values() if d["group"] is g)
            limit = g.max_unavailable if g.action == "roll" else len(self.left[g.name]) + busy
            while self.left[g.name] and busy < limit:
                node = self.left[g.name].pop(0)
                wait = self.p.drain_timeout_s if g.action == "roll" else self.p.delete_timeout_s
                waiting = sorted(b.id for b in self.c.brokers if b.node == node)
                self.active[node] = {"group": g, "deadline": self.t + wait, "waiting": waiting, "all": list(waiting)}
                busy, changed = busy + 1, True
        return changed

    def may_evict(self, b: int) -> bool:
        names = self.broker[b].pdbs
        if len(names) > 1:  # the eviction API refuses a pod that two budgets select
            return False
        if self.gated:
            return self.in_sync()
        if not names:
            return True
        members = self.members[names[0]]
        return self.pdb[names[0]].allowed(sum(m in self.up for m in members), len(members)) > 0

    def evict(self) -> bool:
        changed = False
        for node in sorted(self.active, key=lambda n: self.rank.get(n, 0)):
            drain = self.active.get(node)
            if drain is None:
                continue
            for b in list(drain["waiting"]):
                if self.may_evict(b):
                    self.take_down(b, drain, "evict")
                    changed = True
            if drain["waiting"] and self.t >= drain["deadline"] - EPS:
                g: Group = drain["group"]
                changed = True
                if g.action != "roll" or g.force:
                    for b in list(drain["waiting"]):
                        self.take_down(b, drain, "kill")
                else:
                    self.failed.append(Failure(g.name, node, self.t, drain["waiting"]))
                    self.log("fail", group=g.name, node=node)
                    self.state[g.name], self.group_end[g.name] = "failed", self.t
                    self.active = {n: d for n, d in self.active.items() if d["group"] is not g}
        return changed

    def take_down(self, b: int, drain: dict, kind: str):
        g: Group = drain["group"]
        self.up.discard(b)
        drain["waiting"].remove(b)
        self.gone_at[b] = self.t + self.p.stop_s
        self.log(kind, broker=b, group=g.name, node=self.broker[b].node)
        if self.broker[b].local_volume:
            return
        if g.action == "replace" or (g.action == "remove" and not self.c.creates_group) or \
                (g.action == "roll" and g.strategy == "MINIMAL"):
            self.homeless[b] = g.name
        else:
            extra = self.p.launch_s if g.action == "remove" else 0
            self.back_at[b] = self.t + self.p.stop_s + extra + self.p.start_s

    def finish_nodes(self) -> bool:
        changed = False
        for node, d in list(self.active.items()):
            if d["waiting"]:
                continue
            g, empty = d["group"], max((self.gone_at[b] for b in d["all"]), default=self.t)
            if g.action == "roll" and g.strategy == "MINIMAL":
                for b in d["all"]:
                    if self.homeless.pop(b, None):
                        self.back_at[b] = empty + self.p.settle_s + self.p.launch_s + self.p.start_s
            if self.t >= empty + (self.p.settle_s if g.action == "roll" else 0) - EPS:
                del self.active[node]
                changed = True
        for g in self.c.groups:
            if self.state[g.name] == "running" and not self.left[g.name] and \
                    not any(d["group"] is g for d in self.active.values()):
                self.state[g.name], self.group_end[g.name], changed = "done", self.t, True
                self.log("done", group=g.name)
                if g.action == "replace":
                    for b in [b for b, name in self.homeless.items() if name == g.name]:
                        del self.homeless[b]
                        self.back_at[b] = self.t + self.p.launch_s + self.p.start_s
        return changed

    def next_time(self) -> float:
        times = list(self.back_at.values())
        for d in self.active.values():
            if d["waiting"]:
                times.append(d["deadline"])
            else:
                settle = self.p.settle_s if d["group"].action == "roll" else 0
                times.append(max(self.gone_at[b] for b in d["all"]) + settle)
        for b in self.up:
            if self.behind[b] > EPS and self.p.catchup_mbps > self.rate[b]:
                times.append(self.t + self.behind[b] / (self.p.catchup_mbps - self.rate[b]))
        return min((t for t in times if t > self.t + 1e-9), default=INF)

    def advance(self, to: float):
        dt, self.t = to - self.t, to
        for b in self.broker:
            if b not in self.up:
                self.behind[b] += self.rate[b] * dt
            elif self.behind[b] > EPS:
                self.behind[b] -= (self.p.catchup_mbps - self.rate[b]) * dt
                if self.behind[b] <= EPS:
                    self.behind[b] = 0.0
                    self.log("sync", broker=b)
        for b, at in sorted(self.back_at.items()):
            if at <= to + 1e-9:
                del self.back_at[b]
                self.up.add(b)
                self.log("ready", broker=b)


class _Classes:
    """Partitions that share copies and minimum behave alike, so they are judged once, as rows of arrays."""

    def __init__(self, cluster: Cluster, bit: dict[int, int]):
        groups = defaultdict(Counter)
        for p in cluster.partitions:
            copies = sum(bit[r] for r in set(p.replicas))
            isr = sum(bit[r] for r in set(p.isr) & set(p.replicas))
            groups[copies, isr, copies & ~isr, p.min_isr][p.topic] += 1
        self.members = list(groups.values())
        self.size = np.array([sum(m.values()) for m in self.members])
        columns = list(zip(*groups, strict=True)) or [(), (), (), ()]
        self.replicas, self.isr, self.absent = (np.array(c, dtype=np.uint64) for c in columns[:3])
        self.need = np.array(columns[3])

    def walk(self, spans):
        """For each span of time: which rows have no leader, and which refuse acks=all writes.

        A replica that stops leaves the in-sync set. The last member never leaves it: while that broker
        is down the partition has no leader, and nobody can rejoin until it is back.
        """
        isr = self.isr
        for start, end, up, sync in spans:
            alive = isr & np.uint64(up)
            leader = alive != 0
            isr = np.where(leader, alive | (self.replicas & np.uint64(sync) & ~self.absent), isr)
            yield start, end, ~leader, ~leader | (np.bitwise_count(isr) < self.need)


def outages(cluster: Cluster, params: Params, spans, classes: _Classes) -> dict[str, Outage]:
    zero = np.zeros(len(classes.size))
    refused, longest, run, offline, first = zero, zero, zero, zero, np.full(len(zero), INF)
    for start, end, dead, closed in classes.walk(spans):
        if end == start:
            continue
        first = np.where(closed, np.minimum(first, start), first)
        refused = np.where(closed, refused + end - start, refused)
        run = np.where(closed, run + end - start, 0)
        longest = np.maximum(longest, run)
        offline = np.where(dead, offline + end - start, offline)
    counts = Counter(p.topic for p in cluster.partitions)
    topics = {t: Outage(t) for t in counts}
    for i in np.flatnonzero(refused):
        for topic, n in classes.members[i].items():
            o = topics[topic]
            o.partitions += n
            o.refused_s, o.longest_s = max(o.refused_s, float(refused[i])), max(o.longest_s, float(longest[i]))
            o.offline_s = max(o.offline_s, float(offline[i]))
            o.first_t = float(first[i]) if o.first_t is None else min(o.first_t, float(first[i]))
            mb = cluster.rates.get(topic, 0) * params.load_pct / 100
            o.refused_mb += n * mb / counts[topic] * float(refused[i]) if mb else 0
    return topics


class Rehearsal:
    """One cluster with one set of safeguards, rolled in as many node orders as it takes."""

    def __init__(self, cluster: Cluster, params: Params, levers: frozenset[str]):
        self.cluster, self.params, self.levers = apply_levers(cluster, levers), params, levers
        self.classes = _Classes(self.cluster, bits(self.cluster))
        self.cache: dict = {}

    def roll(self, order: tuple[str, ...]) -> Result:
        r = _Roll(self.cluster, self.params, self.levers, order).run()
        key = tuple(r.spans)
        if key not in self.cache:
            self.cache[key] = outages(self.cluster, self.params, r.spans, self.classes)
        r.topics = self.cache[key]
        r.refused_mb = sum(o.refused_mb for o in r.topics.values())
        return r

    def orders(self) -> tuple[list[tuple[str, ...]], bool]:
        """Node orders to try, and whether that is all of them. EKS picks the nodes at random."""
        by_group = defaultdict(list)
        for b in self.cluster.moving:
            if b.node not in by_group[b.group]:
                by_group[b.group].append(b.node)
        sets = list(by_group.values()) if "serial" in self.levers else [[n for s in by_group.values() for n in s]]
        if math.prod(math.factorial(len(s)) for s in sets) <= ALL_ORDERS_UP_TO:
            return [sum(c, ()) for c in itertools.product(*(itertools.permutations(s) for s in sets))], True
        # A roll of a large cluster is slower to judge, so fewer orders of it are drawn.
        sample = max(10, min(SAMPLED_ORDERS, 30_000_000 // (len(self.cluster.brokers) ** 2 * (1000 + len(self.classes.size)))))
        rng = random.Random(7)
        return [sum((tuple(rng.sample(s, len(s))) for s in sets), ()) for _ in range(sample)], False

    def budget_pct(self, r: Result) -> float:
        """Share of a 30 day write budget that this roll spends."""
        total = sum(self.cluster.rates.get(t, 0) for t in r.topics)
        month = (1 - self.params.slo_pct / 100) * total * 30 * 86400
        return 100 * r.refused_mb / month if month else 0.0

    def verdict(self, r: Result) -> str:
        if self.cluster.blockers or self.broken_before or r.failed or r.stuck or r.never_started or r.never_in_sync:
            return "hold"
        if any(o.offline_s for o in r.topics.values()):
            return "hold"
        longest = max((o.longest_s for o in r.topics.values()), default=0)
        if not longest:
            return "cost" if r.killed else "go"
        fits = self.budget_pct(r) + self.params.budget_used_pct <= 100
        return "cost" if longest <= self.params.delivery_timeout_s and fits else "hold"

    @property
    def broken_before(self) -> int:
        return sum(len(p.isr) < len(p.replicas) for p in self.cluster.partitions)

    def counts_by_span(self, spans) -> list[tuple[int, int]]:
        """Partitions that refuse writes, and those with no leader, in each span."""
        size = self.classes.size
        return [(int(size[closed].sum()), int(size[dead].sum())) for _, _, dead, closed in self.classes.walk(spans)]

    def holds(self) -> bool:
        """True as soon as one order ends in a hold."""
        return any(self.verdict(self.roll(order)) == "hold" for order in self.orders()[0])

    def rehearse(self, until_hold: bool = False) -> tuple[Result, str, dict]:
        """The worst roll, its verdict, and how the orders divide. Stops at the first hold if that is enough."""
        orders, complete = self.orders()
        tally = Counter()
        worst, worst_key = None, None
        for order in orders:
            r = self.roll(order)
            v = self.verdict(r)
            tally[v] += 1
            offline = max((o.offline_s for o in r.topics.values()), default=0)
            key = (("go", "cost", "hold").index(v), r.refused_mb, offline, len(r.failed), r.in_sync_at or INF)
            if worst is None or key > worst_key:
                worst, worst_key = r, key
            if until_hold and v == "hold":
                break
        verdict = ("go", "cost", "hold")[worst_key[0]]
        return worst, verdict, {"tried": len(orders), "all": complete, **{v: tally[v] for v in ("go", "cost", "hold")}}


def simulate(cluster: Cluster, params: Params, levers: frozenset[str], order: tuple[str, ...]) -> Result:
    """One roll. `order` ranks the nodes: who is picked first, and who wins when two drains wait."""
    return Rehearsal(cluster, params, levers).roll(order)


def usable_levers(cluster: Cluster) -> list[str]:
    """The safeguards that would change something for this cluster and this plan."""
    out = []
    if any(not b.pdbs for b in cluster.moving):
        out.append("add_pdb")
    if any(g.force and g.action == "roll" for g in cluster.groups):
        out.append("no_force")
    out.append("wait_isr")
    if len(cluster.groups) > 1:
        out.append("serial")
    if any(g.max_unavailable > 1 and g.action == "roll" for g in cluster.groups):
        out.append("one_node")
    if any(old != new for old, new in topic_fixes(cluster)):
        out.append("fix_topics")
    return out


def smallest_fix(cluster: Cluster, params: Params) -> dict | None:
    """The shortest list of safeguards that clears every order tried, or the cheapest one with a cost."""
    levers, fallback, least = usable_levers(cluster), None, INF
    for size in range(len(levers) + 1):
        for combo in itertools.combinations(levers, size):
            trial = Rehearsal(cluster, params, frozenset(combo))
            worst, verdict, _ = trial.rehearse(until_hold=True)
            if verdict == "go":
                return {"levers": list(combo), "verdict": "go"}
            if verdict == "cost" and worst.refused_mb < least:
                least, fallback = worst.refused_mb, {"levers": list(combo), "verdict": "cost"}
    return fallback

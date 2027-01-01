"""Plays one school morning in steps of 15 seconds: traffic, autoscaler, rollouts, connections."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field

from .autoscaler import Scaler, desired
from .budget import pairs, share, through_pool
from .files import Repo, Service

__all__ = ["TICK", "Result", "clock", "effort", "holds", "run", "share"]

TICK = 15
WARM_UP = 600
SHORT = 0.001  # a service is short when over 0.1% of its requests find no room


def clock(seconds: int) -> str:
    h, m, s = seconds // 3600, seconds // 60 % 60, seconds % 60
    return f"{h:02d}:{m:02d}" + (f":{s:02d}" if s else "")


class Pod:
    __slots__ = ("born", "gone", "got", "ready", "ready_at", "spec", "want")

    def __init__(self, spec, want: int, now: int, ready_seconds: int):
        self.spec, self.want, self.born = spec, want, now
        self.ready_at = now + ready_seconds
        self.got, self.ready, self.gone = 0, False, False


@dataclass
class Worst:
    at: str
    offered: int
    served: int
    cause: str


@dataclass
class ServiceTrack:
    pods: list[int] = field(default_factory=list)
    ready: list[int] = field(default_factory=list)
    offered: list[float] = field(default_factory=list)
    served: list[float] = field(default_factory=list)
    worst: Worst | None = None
    short_from: str | None = None
    lost: float = 0.0


@dataclass
class JobTrack:
    planned: str
    started: str | None = None
    finished: str | None = None
    failed: str | None = None


@dataclass
class TickTrack:
    time: int
    used: dict[str, int]
    refused: int
    usable: int
    clean: bool


@dataclass
class Result:
    ticks: list[TickTrack] = field(default_factory=list)
    services: dict[str, ServiceTrack] = field(default_factory=dict)
    jobs: dict[str, JobTrack] = field(default_factory=dict)
    first_refused: str | None = None
    worst_refused: int = 0
    client_refused: int = 0
    steps: list[dict] = field(default_factory=list)
    recovered_at: str | None = None

    def at(self, text: str) -> TickTrack:
        return next(t for t in self.ticks if clock(t.time) == text)

    @property
    def clean(self) -> bool:
        return (self.first_refused is None and not self.client_refused
                and all(s.worst is None for s in self.services.values())
                and all(j.failed is None for j in self.jobs.values()))


class Workload:
    def __init__(self, spec: Service, pooled: bool, now: int):
        self.spec, self.pooled = spec, pooled
        self.scaler = Scaler(spec.hpa) if spec.hpa else None
        self.size = spec.hpa.min if spec.hpa else spec.replicas
        self.usage = 0.0
        self.pods = [self.new_pod(now) for _ in range(self.size)]
        for p in self.pods:
            p.ready_at = now

    def new_pod(self, now: int) -> Pod:
        return Pod(self.spec, self.spec.per_pod, now, self.spec.ready_seconds)

    def template(self) -> tuple:
        s = self.spec
        return s.per_pod, s.host, s.user, s.dbname, s.cpu_limit, s.cpu_request

    def change(self, spec: Service, pooled: bool, now: int) -> bool:
        """True when the pods themselves must be replaced."""
        before = self.template()
        self.spec, self.pooled = spec, pooled
        if spec.hpa:
            self.scaler = self.scaler or Scaler(spec.hpa)
            self.scaler.h = spec.hpa
        else:
            self.scaler, self.size = None, spec.replicas
        if self.template() != before:
            return True
        for p in self.pods:
            p.spec = spec
        return False

    def autoscale(self, now: int) -> None:
        if self.scaler:
            ready = sum(p.ready for p in self.pods)
            want = desired(self.spec.hpa, self.size, min(ready, self.size), self.usage)
            self.size = self.scaler.step(now, self.size, want)

    @property
    def old(self) -> list[Pod]:
        return [p for p in self.pods if p.spec is not self.spec]

    def drop(self, count: int, among: list[Pod]) -> None:
        # Kubernetes removes pods that are not ready first, then the youngest.
        for p in sorted(among, key=lambda p: (p.ready, -p.born))[:max(0, count)]:
            p.gone, p.got = True, 0
        self.pods = [p for p in self.pods if not p.gone]

    def reconcile(self, now: int) -> None:
        old = self.old
        if not old:
            self.drop(len(self.pods) - self.size, self.pods)
            self.pods += [self.new_pod(now) for _ in range(self.size - len(self.pods))]
            return
        surge, down = share(self.spec.surge, self.size, True), share(self.spec.unavailable, self.size, False)
        if not surge and not down:
            down = 1
        floor = self.size - down
        new = [p for p in self.pods if p.spec is self.spec]
        # As the Deployment controller: clear unready old pods, but only as far as the floor allows.
        new_unready = sum(not p.ready for p in new)
        room = len(self.pods) - floor - new_unready
        if room > 0:
            unready = [p for p in old if not p.ready]
            self.drop(min(room, len(unready)), unready)
            spare = sum(p.ready for p in self.pods) - floor
            self.drop(min(spare, room), [p for p in self.pods if p.spec is not self.spec and p.ready])
        over = len(self.pods) - self.size - surge
        if over > 0:
            self.drop(over, self.old)
        new_count = sum(p.spec is self.spec for p in self.pods)
        add = min(self.size - new_count, self.size + surge - len(self.pods))
        self.pods += [self.new_pod(now) for _ in range(max(0, add))]


class Morning:
    def __init__(self, repo: Repo, traffic: float, steps: list[tuple[int, str, Repo]]):
        self.repo, self.scale = repo, traffic / 100
        self.steps = sorted(steps, key=lambda s: s[0])
        self.now = repo.start * 60 - WARM_UP
        self.usable, self.down_until = repo.db.usable, -1
        self.limit = repo.db.max_connections
        self.loads = {n: ([t * 60 for t, _ in pts], [v * self.scale for _, v in pts]) for n, pts in repo.traffic.items()}
        self.work = {s.name: Workload(s, through_pool(repo, s), self.now)
                     for s in repo.services if s.kind == "deployment"}
        self.pooler_pods: dict[str, list[Pod]] = {}
        self.queue: list[Pod] = []
        self.set_poolers(repo)
        self.queue += [p for w in self.work.values() for p in w.pods if p.spec.via not in self.pooler_pods]
        for pods in self.pooler_pods.values():
            for p in pods:
                p.ready_at = self.now
        self.jobs: list[dict] = []
        self.rolling: dict[str, dict] = {}
        self.out = Result(services={n: ServiceTrack() for n in self.work})

    def set_poolers(self, repo: Repo) -> None:
        for p in repo.poolers:
            want = p.pool_size * len(pairs(repo, p.name))
            if p.mode == "session" or not want:
                continue
            have = self.pooler_pods.get(p.name)
            if have and have[0].want == want and len(have) == p.replicas:
                continue
            for pod in have or []:
                pod.gone, pod.got = True, 0
            self.pooler_pods[p.name] = [Pod(p, want, self.now, p.ready_seconds) for _ in range(p.replicas)]
            self.queue += self.pooler_pods[p.name]

    def load(self, name: str) -> float:
        if name not in self.loads:
            return 0.0
        times, values = self.loads[name]
        i = bisect_right(times, self.now)
        if i == 0:
            return values[0]
        if i == len(times):
            return values[-1]
        part = (self.now - times[i - 1]) / (times[i] - times[i - 1])
        return values[i - 1] + part * (values[i] - values[i - 1])

    def apply_steps(self) -> None:
        while self.steps and self.steps[0][0] * 60 <= self.now:
            _, key, repo = self.steps.pop(0)
            record = {"fix": key, "at": clock(self.now), "finished": None, "rollout": None, "restart": False}
            for other in self.rolling.values():
                other["replaced"] = True
            self.rolling = {}
            if repo.db.max_connections != self.limit:
                self.limit, self.usable = repo.db.max_connections, repo.db.usable
                self.down_until = self.now + repo.db.restart_seconds
                record["restart"] = True
            self.repo = repo
            self.set_poolers(repo)
            for s in repo.services:
                if s.name in self.work and self.work[s.name].change(s, through_pool(repo, s), self.now):
                    record["rollout"] = s.name
                    self.rolling[s.name] = record
            if not record["rollout"] and not record["restart"]:
                record["finished"] = clock(self.now)
            self.out.steps.append(record)

    def run_jobs(self) -> None:
        for s in self.repo.services:
            if s.kind == "cronjob" and any(m * 60 == self.now for m in s.fires):
                pods = [Pod(s, s.per_pod, self.now, 0) for _ in range(s.parallelism)]
                self.queue += pods
                self.jobs.append({"spec": s, "pods": pods, "at": self.now, "end": None,
                                  "track": JobTrack(clock(self.now))})
        for j in self.jobs:
            s, track = j["spec"], j["track"]
            if not j["pods"]:
                continue
            if j["end"] is not None and self.now >= j["end"]:
                track.finished = clock(self.now)
            elif s.deadline_seconds and self.now >= j["at"] + s.deadline_seconds:
                track.failed = clock(self.now)
            else:
                continue
            for p in j["pods"]:
                p.gone, p.got = True, 0
            j["pods"] = []

    def connect(self) -> None:
        """First come, first served: nobody gives a connection back for somebody else."""
        self.queue = [p for p in self.queue if not p.gone]
        if self.now < self.down_until:
            for p in self.queue:
                p.got = 0
            self.free = 0
        else:
            self.free = self.usable - sum(p.got for p in self.queue)
            for p in self.queue:
                if self.free <= 0:
                    break
                take = min(self.free, p.want - p.got)
                p.got += take
                self.free -= take
        self.refused = sum(p.want - p.got for p in self.queue)
        for p in self.queue:
            p.ready = p.got > 0 and self.now >= p.ready_at
        self.slots, self.clients = {}, {}
        for name, pods in self.pooler_pods.items():
            up = [p for p in pods if p.ready]
            users = max(1, len(pairs(self.repo, name)))
            self.slots[name] = sum(p.got for p in up) / users
            self.clients[name] = sum(p.spec.max_clients for p in up)
        self.turned_away = 0
        for w in self.work.values():
            for p in w.pods:
                via = p.spec.via
                if via not in self.slots:
                    continue
                p.got = p.want if self.slots[via] >= 1 and self.clients[via] >= p.want else 0
                self.clients[via] -= p.got
                if self.slots[via] >= 1:
                    self.turned_away += p.want - p.got
                p.ready = p.got > 0 and self.now >= p.ready_at

    def serve(self, w: Workload, offered: float) -> tuple[float, str]:
        ready = [p for p in w.pods if p.ready]
        w.usage = 0.0
        if not offered:
            return 0.0, ""
        if not ready:
            return 0.0, "database" if self.now < self.down_until else "connections"
        each, done, cause = offered / len(ready), [], "processor"
        for p in ready:
            by_cpu, by_db = p.spec.cpu_limit * 1000 / p.spec.cpu_ms, p.got * 1000 / p.spec.db_ms
            done.append(min(each, by_cpu, by_db))
            if by_db < each and by_db < by_cpu:
                cause = "pool"
        pooled = [i for i, p in enumerate(ready) if p.spec.via in self.slots]
        if pooled:
            room = self.slots[ready[pooled[0]].spec.via] * 1000 / w.spec.db_ms
            total = sum(done[i] for i in pooled)
            if total > room:
                cause = "pool"
                for i in pooled:
                    done[i] *= room / total
        w.usage = sum(d * p.spec.cpu_ms / 1000 / p.spec.cpu_request for d, p in zip(done, ready, strict=True))
        if any(not p.got and self.now >= p.ready_at for p in w.pods):
            cause = "connections"
        elif cause == "processor" and w.spec.hpa and w.size < w.spec.hpa.max:
            cause = "start"
        return sum(done), cause

    def tick(self, record: bool) -> None:
        if record:
            self.apply_steps()
        for w in self.work.values():
            w.autoscale(self.now)
            before = len(w.pods)
            kept = set(map(id, w.pods))
            w.reconcile(self.now)
            if len(w.pods) != before or any(id(p) not in kept for p in w.pods):
                self.queue += [p for p in w.pods if id(p) not in kept and p.spec.via not in self.pooler_pods]
        if record:
            self.run_jobs()
        self.connect()
        clean = not self.refused and not self.turned_away and self.now >= self.down_until
        for name, w in self.work.items():
            offered = self.load(name)
            served, cause = self.serve(w, offered)
            if record:
                clean = self.note_service(name, w, offered, served, cause) and clean
        if record:
            self.note_tick(clean)
        self.now += TICK

    def note_service(self, name: str, w: Workload, offered: float, served: float, cause: str) -> bool:
        t = self.out.services[name]
        t.pods.append(len(w.pods))
        t.ready.append(sum(p.ready for p in w.pods))
        t.offered.append(offered)
        t.served.append(served)
        missing = offered - served
        t.lost += missing * TICK
        if missing <= SHORT * offered:
            return True
        t.short_from = t.short_from or clock(self.now)
        if t.worst is None or missing > t.worst.offered - t.worst.served + 0.5:
            t.worst = Worst(clock(self.now), round(offered), round(served), cause)
        return False

    def note_tick(self, clean: bool) -> None:
        for j in self.jobs:
            if j["pods"] and j["end"] is None and all(p.got == p.want for p in j["pods"]):
                j["end"] = self.now + j["spec"].run_minutes * 60
                j["track"].started = clock(self.now)
        used: dict[str, int] = {}
        for name, w in self.work.items():
            used[name] = sum(p.got for p in w.pods if p.spec.via not in self.pooler_pods)
        for name, pods in self.pooler_pods.items():
            used[name] = sum(p.got for p in pods)
        for j in self.jobs:
            used[j["spec"].name] = used.get(j["spec"].name, 0) + sum(p.got for p in j["pods"])
        out = self.out
        if self.refused and self.now >= self.down_until and out.first_refused is None:
            out.first_refused = clock(self.now)
        out.worst_refused = max(out.worst_refused, self.refused if self.now >= self.down_until else 0)
        out.client_refused = max(out.client_refused, self.turned_away)
        out.ticks.append(TickTrack(self.now, {k: v for k, v in used.items() if v}, self.refused, self.usable, clean))
        for record in out.steps:
            if record["finished"] or record.get("replaced"):
                continue
            w = self.work.get(record["rollout"])
            if (w is None or (not w.old and all(p.ready for p in w.pods))) and self.now >= self.down_until:
                record["finished"] = clock(self.now)

    def play(self, until_bad: bool = False) -> Result:
        start, end = self.repo.start * 60, self.repo.end * 60
        while self.now < start:
            self.tick(False)
        while self.now <= end and not (until_bad and self.out.ticks and not self.out.ticks[-1].clean):
            self.tick(True)
        out = self.out
        for j in self.jobs:
            old, new = out.jobs.get(j["spec"].name), j["track"]
            if old is None or (new.failed and not old.failed) or (not new.started and old.started):
                out.jobs[j["spec"].name] = new
        if out.ticks and out.ticks[-1].clean:
            bad = [i for i, t in enumerate(out.ticks) if not t.clean]
            last_step = max((i for i, t in enumerate(out.ticks) for s in out.steps if clock(t.time) == s["at"]), default=0)
            out.recovered_at = clock(out.ticks[max(bad[-1] + 1 if bad else 0, last_step)].time)
        return out


def run(repo: Repo, traffic: float = 100, steps: list[tuple[int, str, Repo]] | None = None) -> Result:
    return Morning(repo, traffic, steps or []).play()


def holds(repo: Repo, traffic: float) -> bool:
    return Morning(repo, traffic, []).play(until_bad=True).clean


def effort(repo: Repo) -> int:
    """Upper bound of pods times steps in one run."""
    pods = sum(s.max_pods for s in repo.services) + sum(p.replicas for p in repo.poolers)
    return pods * ((repo.end - repo.start) * 60 + WARM_UP) // TICK

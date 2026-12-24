"""Play one rollout second by second: kubelet probes, the Deployment controller, the autoscaler,
lagging endpoints and the requests that go wrong on the way."""

import math
import time
from collections import Counter, deque
from contextvars import ContextVar
from dataclasses import dataclass, field

from .controller import ReplicaSet, fenceposts, settle
from .facts import Facts, Release
from .manifests import MAX_PODS, Bundle, BundleError, Probe, replicas_after_sync

LEAD_IN = 10
LONGEST = 3600
# Kubernetes doubles the wait between container restarts, from 10 s up to 5 minutes.
BACKOFF = [0, 10, 20, 40, 80, 160, 300]
HPA_PERIOD = 15
HPA_TOLERANCE = 0.1
# Many pods replaced one by one take seconds of real work per rehearsal. A visitor gets an answer or a reason.
give_up_at: ContextVar[float] = ContextVar("give_up_at", default=math.inf)


@dataclass
class Pod:
    number: int
    version: str
    template: Bundle
    created: int
    starts: int
    boots: int
    started: int | None = None
    listening: int | None = None
    startup_done: bool = False
    startup_misses: int = 0
    live_misses: int = 0
    ready_streak: int = 0
    ready_since: int | None = None
    routed: int | None = None
    restarts: int = 0
    deleted: int | None = None
    sigterm: int | None = None
    gone: int | None = None
    left: int | None = None
    hot: bool = False
    spans: list = field(default_factory=list)


@dataclass
class Result:
    lost: dict[str, int]
    failed: int
    requests: int
    completed: bool
    finished_at: int | None
    stuck_at: int | None
    rolled_back_at: int | None
    restarts: dict[str, int]
    peak_connections_wanted: int
    least_capacity: float
    live_replicas: int
    replicas_after_sync: int
    surge: int
    unavailable: int
    failing_at_end: float
    peak_new_share: float
    seconds: list[dict]
    pods: list[dict]
    events: list[dict]


def live_replicas(before: Bundle, facts: Facts, rps: float) -> int:
    scaler = before.autoscaler
    if scaler is None:
        return before.replicas or 1
    wanted = math.ceil(round(rps / (facts.rps_per_pod * scaler.target), 6))
    return min(scaler.maximum, max(scaler.minimum, wanted))


class Rollout:
    def __init__(self, before: Bundle, after: Bundle, facts: Facts, rps: float, release: Release):
        self.before, self.after = before, after
        self.facts, self.rps, self.release = facts, rps, release
        self.live = live_replicas(before, facts, rps)
        self.after_sync = replicas_after_sync(before, after, self.live)
        self.desired = self.live
        self.target = "old"
        self.applied = False
        surge, _ = self.limits()
        self.sets = {"old": ReplicaSet(self.live, self.live, self.live, self.live + surge), "new": ReplicaSet()}
        self.pods: list[Pod] = []
        self.finished: list[Pod] = []
        self.count = 0
        self.lost: Counter = Counter()
        self.restarts: Counter = Counter()
        self.events: list[dict] = []
        self.seconds: list[dict] = []
        self.share = 0.0
        self.requests = 0.0
        self.peak_wanted = 0
        self.last_progress = 0
        self.progress_mark: tuple = ()
        self.stuck_at: int | None = None
        self.rolled_back_at: int | None = None
        self.undo_due: int | None = None
        self.window: deque = deque(maxlen=release.window_s)
        self.peak_new_share = 0.0
        for _ in range(self.live):
            pod = self.create("old", -LEAD_IN - 3600)
            pod.starts = pod.started = pod.listening = pod.ready_since = pod.routed = pod.created
            pod.startup_done = True
            pod.hot = True
            self.phase(pod, "serving", -LEAD_IN)

    # pods

    def create(self, version: str, t: int) -> Pod:
        self.count += 1
        template = self.before if version == "old" else self.after
        start = t + self.facts.pull_s
        pod = Pod(self.count, version, template, t, start, start + self.facts.boot_s)
        self.pods.append(pod)
        return pod

    def phase(self, pod: Pod, name: str, t: int) -> None:
        if not pod.spans or pod.spans[-1][0] != name:
            pod.spans.append((name, t))

    def warmth(self, pod: Pod, t: int) -> float:
        if pod.listening is None:
            return 0.0
        cold = self.facts.cold_percent / 100
        if self.facts.warm_s == 0:
            return 1.0
        return min(1.0, cold + (1 - cold) * (t - pod.listening) / self.facts.warm_s)

    def crash(self, pod: Pod, t: int, why: str) -> None:
        self.restarts[why] += 1
        wait = BACKOFF[min(pod.restarts, len(BACKOFF) - 1)]
        pod.restarts += 1
        pod.starts = t + max(1, wait)
        pod.boots = pod.starts + self.facts.boot_s
        pod.started = pod.listening = pod.ready_since = pod.routed = None
        pod.startup_done = pod.hot = False
        pod.startup_misses = pod.live_misses = pod.ready_streak = 0
        self.phase(pod, "crashed", t)
        if self.restarts[why] == 1:
            text = {
                "database": "PostgreSQL refuses a new pod: no connection slots left",
                "liveness": "The liveness probe kills a pod that was still booting",
                "startup": "The startup probe gives up on a pod that was still booting",
            }[why]
            self.event(t, "bad", text)

    def event(self, t: int, kind: str, text: str) -> None:
        self.events.append({"t": t, "kind": kind, "text": text})

    def connections(self) -> int:
        holding = sum(1 for p in self.pods if p.listening is not None)
        return self.facts.db_other + holding * self.facts.db_pool

    def boot(self, t: int) -> None:
        for pod in self.pods:
            if pod.deleted is not None:
                continue
            if pod.started is None and t >= pod.starts:
                pod.started = t
                self.phase(pod, "booting", t)
            if pod.started is not None and pod.listening is None and t >= pod.boots:
                if self.facts.db_pool and self.facts.db_max:
                    wanted = self.connections() + self.facts.db_pool
                    if wanted > self.facts.db_max:
                        self.crash(pod, t, "database")
                        continue
                pod.listening = t
                self.phase(pod, "warming" if self.facts.warm_s else "waiting", t)
        if self.facts.db_pool:
            running = sum(1 for p in self.pods if p.started is not None or p.restarts)
            self.peak_wanted = max(self.peak_wanted, self.facts.db_other + running * self.facts.db_pool)

    def answers(self, pod: Pod, probe: Probe, t: int, readiness: bool = False) -> bool:
        if pod.listening is None:
            return False
        if readiness and pod.version == "new" and self.release.outcome == "never_ready":
            return False
        waits_for_warm = self.facts.warm_path and probe.path == self.facts.warm_path
        return not waits_for_warm or t - pod.listening >= self.facts.warm_s

    @staticmethod
    def due(pod: Pod, probe: Probe, t: int) -> bool:
        # The kubelet ticks once per period from container start and skips ticks inside the initial delay.
        age = t - pod.started
        return age >= probe.initial_delay and age % probe.period == 0

    def probe(self, t: int) -> None:
        for pod in self.pods:
            if pod.started is None or pod.deleted is not None or (pod.version == "old" and pod.created < 0):
                continue
            template, just_started_up = pod.template, False
            if not pod.startup_done:
                startup = template.startup
                if startup is None:
                    pod.startup_done = True
                elif self.due(pod, startup, t):
                    if self.answers(pod, startup, t):
                        pod.startup_done = just_started_up = True
                    else:
                        pod.startup_misses += 1
                        if pod.startup_misses >= startup.failures:
                            self.crash(pod, t, "startup")
                            continue
                if not pod.startup_done:
                    continue
            live = template.liveness
            if live and self.due(pod, live, t):
                pod.live_misses = 0 if self.answers(pod, live, t) else pod.live_misses + 1
                if pod.live_misses >= live.failures:
                    self.crash(pod, t, "liveness")
                    continue
            ready = template.readiness
            if pod.ready_since is None:
                if ready is None:
                    pod.ready_since = t
                elif self.due(pod, ready, t) or (just_started_up and t - pod.started >= ready.initial_delay):
                    pod.ready_streak = pod.ready_streak + 1 if self.answers(pod, ready, t, True) else 0
                    if pod.ready_streak >= ready.successes:
                        pod.ready_since = t
                if pod.ready_since is not None and pod.routed is None:
                    pod.routed = t + self.facts.propagation_s

    def delete(self, pod: Pod, t: int) -> None:
        pod.deleted = t
        template, facts = pod.template, self.facts
        hook = min(template.pre_stop, template.grace)
        pod.sigterm = t + hook
        pod.left = t + facts.propagation_s
        # Slow requests that arrived last have been running this long when SIGTERM comes.
        still_slow = max(0, facts.slow_s - max(0, hook - facts.propagation_s)) if facts.slow_percent else 0
        drain = min(still_slow, template.grace - hook) if facts.on_sigterm == "drain" else 0
        pod.gone = pod.sigterm + max(1, drain)
        in_traffic = pod.routed is not None and pod.routed < t and pod.listening is not None
        if in_traffic and still_slow > drain:
            self.lost["cut"] += self.share * facts.slow_percent / 100 * (still_slow - drain)
        self.phase(pod, "stopping", t)

    # control loops

    def limits(self) -> tuple[int, int]:
        rules = self.after if self.applied else self.before
        return fenceposts(rules.surge, rules.unavailable, self.desired)

    def current(self, version: str) -> list[Pod]:
        return [p for p in self.pods if p.version == version and p.deleted is None]

    def available(self, version: str, t: int) -> int:
        wait = self.after.min_ready
        return sum(1 for p in self.current(version) if p.ready_since is not None and t - p.ready_since >= wait)

    def control(self, t: int) -> None:
        for name, rs in self.sets.items():
            rs.available = self.available(name, t)
        new, old = self.sets[self.target], self.sets["old" if self.target == "new" else "new"]
        if self.after.strategy == "Recreate" and self.applied:
            old.spec = 0
            other = "old" if self.target == "new" else "new"
            if not any(p.version == other and (p.gone is None or p.gone > t) for p in self.pods):
                new.spec = self.desired
        else:
            surge, unavailable = self.limits()
            settle(self.desired, surge, unavailable, old, new)
        for name, rs in self.sets.items():
            pods = self.current(name)
            for _ in range(rs.spec - len(pods)):
                if len(self.pods) >= 3 * MAX_PODS:
                    raise BundleError("This rollout would run too many pods at once to rehearse here.")
                self.phase(self.create(name, t), "starting", t)
            if len(pods) > rs.spec:
                pods.sort(key=lambda p: (p.ready_since is not None, -(p.ready_since or 0), -p.number))
                for pod in pods[: len(pods) - rs.spec]:
                    self.delete(pod, t)

    def autoscale(self, t: int, used: float) -> None:
        scaler = self.after.autoscaler
        if scaler is None or t <= 0 or t % HPA_PERIOD:
            return
        now = self.desired
        if now < scaler.minimum:
            wanted = scaler.minimum
        else:
            wanted = math.ceil(round(used / scaler.target, 6))
            if wanted <= now * (1 + HPA_TOLERANCE):
                return  # scaling down waits out the default 5 minute stabilisation window
            wanted = min(wanted, scaler.maximum, max(now + 4, now * 2))
        if wanted > now:
            self.desired = wanted
            self.event(t, "info", f"The autoscaler asks for {wanted} pods instead of {now}")

    def watch(self, t: int) -> None:
        """The progress deadline, and the pipeline that undoes a bad release."""
        if not self.applied or self.rolled_back_at is not None:
            return
        new, old = self.sets["new"], self.sets["old"]
        ready = sum(1 for p in self.current("new") if p.ready_since is not None)
        mark = (new.spec, -old.spec, ready, new.available)
        if not self.progress_mark or any(a > b for a, b in zip(mark, self.progress_mark, strict=True)):
            self.last_progress = t
        self.progress_mark = mark
        if self.stuck_at is None and not self.done() and t - self.last_progress >= self.after.deadline:
            self.stuck_at = t
            self.event(t, "bad", "progressDeadlineSeconds is over: the rollout is marked as failed")
            self.schedule_undo(t)
        size = self.release.window_s
        if self.undo_due is None and len(self.window) == size:
            wrong, asked = map(sum, zip(*self.window, strict=True))
            if asked and wrong / asked * 100 >= self.release.threshold_percent:
                self.event(t, "bad", f"New version fails {wrong / asked:.0%} of its requests over {size} s")
                self.schedule_undo(t)

    def undo(self, t: int) -> None:
        if self.undo_due == t:
            self.rolled_back_at = t
            self.target = "old"
            self.event(t, "good", "Automatic rollback: the previous version is the target again")

    def schedule_undo(self, t: int) -> None:
        if self.release.rollback and self.undo_due is None:
            self.undo_due = t + self.release.rollback_takes_s

    def done(self) -> bool:
        new, old = self.sets[self.target], self.sets["old" if self.target == "new" else "new"]
        return old.spec == 0 and new.spec == self.desired == new.available

    # requests

    def serve(self, t: int) -> float:
        facts, rps = self.facts, self.rps
        routed = [
            p for p in self.pods if p.routed is not None and p.routed <= t and (p.left is None or t < p.left)
        ]
        lost: Counter = Counter()
        share = rps / len(routed) if routed else 0.0
        capacity = used = asked_new = wrong_new = 0.0
        if not routed:
            lost["nobody"] = rps
        self.share = share
        for pod in routed:
            if pod.version == "new":
                asked_new += share
            if pod.sigterm is not None and t >= pod.sigterm:
                lost["shutdown"] += share
                continue
            if pod.listening is None:
                lost["booting"] += share
                continue
            room = facts.rps_per_pod if pod.hot else facts.rps_per_pod * self.warmth(pod, t)
            capacity += room
            served = min(share, room)
            used += served / room
            if share > room:
                lost["cold" if share <= facts.rps_per_pod else "short"] += share - room
            if pod.version == "new" and self.release.outcome != "healthy":
                bad = 1.0 if self.release.outcome == "never_ready" else self.release.error_percent / 100
                lost["errors"] += served * bad
                wrong_new += served * bad
        if t >= 0:
            self.lost.update(lost)
            self.requests += rps
            if asked_new or self.window:
                self.window.append((wrong_new, asked_new))
            if rps:
                self.peak_new_share = max(self.peak_new_share, asked_new / rps)
        self.seconds.append(
            {"t": t, "capacity": round(capacity, 1), "lost": {k: round(v, 2) for k, v in lost.items() if v > 1e-9}}
        )
        return used

    def draw(self, t: int) -> None:
        for pod in self.pods:
            if pod.hot or pod.deleted is not None or pod.listening is None:
                continue
            warm = self.warmth(pod, t) >= 1
            if pod.ready_since is None:
                self.phase(pod, "waiting" if warm else "warming", t)
            else:
                pod.hot = warm
                self.phase(pod, "serving" if warm else "cold", t)

    def run(self) -> Result:
        t, quiet, used = -LEAD_IN, 0, 0.0
        while True:
            if t % 60 == 0 and time.monotonic() > give_up_at.get():
                raise BundleError(
                    "This rollout has too many pods and steps to rehearse here in time. "
                    "Try fewer replicas, a larger maxSurge or a shorter boot."
                )
            for pod in [p for p in self.pods if p.gone is not None and p.gone <= t and p.left <= t]:
                self.pods.remove(pod)
                self.finished.append(pod)
            if t == 0:
                self.target, self.applied = "new", True
                self.desired = self.after_sync
                self.event(0, "info", "Argo CD applies the change")
                if self.after_sync != self.live:
                    self.event(0, "bad", f"The sync sets replicas from {self.live} to {self.after_sync}")
            self.boot(t)
            self.probe(t)
            if t >= 0:
                self.undo(t)
                self.control(t)
                self.watch(t)
            self.draw(t)
            used = self.serve(t)
            self.autoscale(t, used)
            settled = (
                t >= 0
                and self.done()
                and all(p.deleted is None and p.routed is not None and p.routed <= t for p in self.pods)
                and all(p.hot or self.warmth(p, t) >= 1 for p in self.pods)
            )
            quiet = quiet + 1 if settled else 0
            waiting_for_undo = self.undo_due is not None and self.rolled_back_at is None
            still_bad = settled and self.release.outcome != "healthy" and self.target == "new" and self.release.rollback
            calm = max(LEAD_IN, self.release.window_s + 1) if still_bad else LEAD_IN
            if quiet > calm and not waiting_for_undo:
                break
            if self.stuck_at is not None and not self.release.rollback and t > self.stuck_at + 30:
                break
            if t >= LONGEST:
                break
            t += 1
        return self.result(t, quiet)

    def result(self, end: int, quiet: int) -> Result:
        completed = quiet > 0
        finished_at = end - quiet + 1 if completed else None
        if completed:
            what = "The previous version serves everything again" if self.rolled_back_at else "Rollout complete"
            self.event(finished_at, "good", what)
        lost = {k: round(v) for k, v in self.lost.items() if round(v) > 0}
        pods = [
            {
                "number": p.number,
                "version": p.version,
                "spans": [{"phase": name, "from": start} for name, start in p.spans],
                "to": min(end, p.gone if p.gone is not None else end),
                "routed": p.routed,
                "sigterm": p.sigterm,
                "left": p.left,
            }
            for p in sorted(self.finished + self.pods, key=lambda p: p.number)
        ]
        return Result(
            lost=lost,
            failed=sum(lost.values()),
            requests=round(self.requests),
            completed=completed,
            finished_at=finished_at,
            stuck_at=self.stuck_at,
            rolled_back_at=self.rolled_back_at,
            restarts=dict(self.restarts),
            peak_connections_wanted=self.peak_wanted,
            least_capacity=min(s["capacity"] for s in self.seconds if s["t"] >= 0),
            live_replicas=self.live,
            replicas_after_sync=self.after_sync,
            surge=fenceposts(self.after.surge, self.after.unavailable, self.after_sync)[0],
            unavailable=fenceposts(self.after.surge, self.after.unavailable, self.after_sync)[1],
            failing_at_end=round(sum(self.seconds[-1]["lost"].values()), 1),
            peak_new_share=self.peak_new_share,
            seconds=self.seconds,
            pods=pods,
            events=sorted(self.events, key=lambda e: e["t"]),
        )


def rehearse(before: Bundle, after: Bundle, facts: Facts, rps: float, release: Release) -> Result:
    return Rollout(before, after, facts, rps, release).run()

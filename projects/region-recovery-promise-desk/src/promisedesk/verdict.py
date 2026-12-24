"""Holds each promise against what the files would really bring back."""

from dataclasses import dataclass, field

from . import judge, kube, schedule, settings, terraform
from .errors import ReadError
from .judge import Facts
from .kube import Cluster
from .schedule import Step
from .settings import Promise, Settings


@dataclass
class Outcome:
    promise: Promise
    verdict: str  # kept, late, stale, late and stale, unknown, never
    minutes: int | None
    loss: int | None
    stores: list[str]  # the stores that decide the verdict
    unknown: list[str] = field(default_factory=list)  # stores nobody can judge from these files
    ends: list[str] = field(default_factory=list)
    estimates: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)


@dataclass
class Result:
    estate: terraform.Estate
    cluster: Cluster
    settings: Settings
    facts: Facts
    people: int
    promises: list[Outcome]
    steps: list[Step]


def read(tf: str, manifests: str, recovery: str) -> tuple[terraform.Estate, Cluster, Settings, Facts]:
    estate, cluster, given = terraform.read(tf), kube.read(manifests), settings.read(recovery)
    for promise in given.promises:
        for name in promise.services:
            if name not in cluster.workloads:
                known = ", ".join(sorted(cluster.workloads))
                raise ReadError(settings.FILE, f"{promise.name} needs {name}, but the manifests only have {known}")
    return estate, cluster, given, judge.judge(estate, cluster, given)


def check(tf: str, manifests: str, recovery: str, people: int | None = None) -> Result:
    estate, cluster, given, facts = read(tf, manifests, recovery)
    crew = people or given.people_on_shift
    outcomes, steps = measure(facts, cluster, given, crew)
    return Result(estate, cluster, given, facts, crew, outcomes, steps)


def measure(facts: Facts, cluster: Cluster, given: Settings, people: int) -> tuple[list[Outcome], list[Step]]:
    needed: dict[str, list[str]] = {}
    for promise in given.promises:
        services = schedule.closure(cluster, promise.services)
        needed[promise.name] = sorted({s for name in services for s in facts.links.get(name, ())})

    def gone(promise: Promise) -> bool:
        return any(facts.stores[s].state == "lost" for s in needed[promise.name])

    # Hands go to what can come back first. A product without its data waits.
    order = sorted(given.promises, key=lambda p: (gone(p), p.back_within))
    steps, ends = schedule.build(facts, cluster, given, order)
    done = schedule.run(steps, people)
    by_key = {s.key: s for s in done}
    outcomes = [_outcome(p, needed[p.name], ends[p.name], facts, cluster, by_key) for p in given.promises]
    return outcomes, done


def _outcome(
    promise: Promise, stores: list[str], ends: list[str], facts: Facts, cluster: Cluster, steps: dict[str, Step]
) -> Outcome:
    road = schedule.upstream(steps, ends)
    states = {name: facts.stores[name] for name in stores}
    estimates = [steps[k].title for k in sorted(road, key=lambda k: steps[k].start) if steps[k].estimate]
    services = schedule.closure(cluster, promise.services)
    images = {r for n in services for r in cluster.workloads[n].repositories}
    conditions = [s.condition for s in states.values()] + [facts.conditions.get(f"image {r}", "") for r in images]
    if "cluster" in road and not facts.cluster:
        conditions.append(facts.conditions.get("state", ""))
    found = Outcome(
        promise, "kept", max(steps[k].end for k in ends), None, stores, ends=ends, estimates=estimates
    )
    found.conditions = sorted({c for c in conditions if c})
    lost = [n for n, s in states.items() if s.state == "lost"]
    if lost:
        return Outcome(promise, "never", None, None, lost, ends=ends)
    found.loss = max((s.loss or 0 for s in states.values() if s.state != "unknown"), default=0)
    late, stale = found.minutes > promise.back_within, found.loss > promise.lose_at_most
    unknown = found.unknown = [n for n, s in states.items() if s.state == "unknown"]
    exposed = any(cluster.workloads[n].hosts for n in promise.services)
    if late or stale:
        found.verdict = " and ".join(w for w, on in (("late", late), ("stale", stale)) if on)
        found.stores = [n for n, s in states.items() if (s.loss or 0) > promise.lose_at_most or s.state == "unknown"]
    elif unknown or (facts.dns_blocked and exposed):
        found.verdict, found.stores = "unknown", unknown
    return found

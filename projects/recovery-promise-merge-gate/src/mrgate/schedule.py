"""The recovery as a list of steps, and who does which step when.

A step needs a person for its first minutes (hands) and then runs by itself (wait). A free person always
takes a step that is ready. If several are ready, the tightest promise goes first, then the longest road.
"""

import heapq
from dataclasses import dataclass, field

from .judge import Facts
from .kube import Cluster
from .settings import Promise, Settings

ATTENDED = 10


@dataclass
class Step:
    key: str
    title: str
    hands: int
    wait: int
    needs: tuple[str, ...]
    rank: int = 0
    estimate: bool = False
    why: str = ""
    start: int = 0
    end: int = 0
    person: int | None = None
    held_by: str = ""  # the step whose end, or whose person, set the start


def closure(cluster: Cluster, names: list[str]) -> set[str]:
    seen, todo = set(), list(names)
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo += cluster.workloads[name].calls
    return seen


@dataclass
class _Builder:
    facts: Facts
    cluster: Cluster
    settings: Settings
    steps: dict[str, Step] = field(default_factory=dict)

    def add(
        self,
        key: str,
        title: str,
        time: str | tuple[int, bool],
        needs: tuple[str, ...] = ("decide",),
        manual: bool = False,
        why: str | None = None,
    ) -> str:
        if key not in self.steps:
            measured = self.settings.measured
            minutes, estimate = (self.settings.minutes(time), time not in measured) if isinstance(time, str) else time
            hands = minutes if manual else min(ATTENDED, minutes)
            if key == "decide":
                hands = 0
            reason = self.facts.why.get(why or key, ("", 0))[0]
            self.steps[key] = Step(key, title, hands, minutes - hands, needs, estimate=estimate, why=reason)
        return key

    def network(self) -> tuple[str, ...]:
        """The network must be there before a database can be restored or a cluster built."""
        if self.facts.network:
            return ("decide",)
        self.add("network", "Build the network", "build_network", self.state())
        return ("network",)

    def state(self) -> tuple[str, ...]:
        if self.facts.state_kept:
            return ("decide",)
        return (self.add("state", "Rebuild the Terraform state", "rebuild_terraform_state", manual=True),)

    def platform(self) -> str:
        if self.facts.cluster:
            return self.add("cluster", "Add nodes to the waiting cluster", "scale_up_cluster")
        needs = tuple(dict.fromkeys(self.state() + self.network()))
        return self.add("cluster", "Build the cluster", "build_cluster", needs)

    def service(self, name: str) -> str:
        work, facts, settings = self.cluster.workloads[name], self.facts, self.settings
        needs = ["decide", self.platform()]
        for store in sorted(facts.links.get(name, ())):
            found = facts.stores[store]
            if found.state != "copied":
                continue
            if found.method == "replica" and found.kind == "database":
                step = self.add(f"store {store}", f"Promote the copy of {store}", "promote_replica")
            elif found.method in ("logs", "backup"):
                known = settings.stores.get(store)
                time = (settings.store(store).restore_minutes(), known is None or known.restore is None)
                step = self.add(f"store {store}", f"Restore {store}", time, self.network())
            else:
                continue
            self.steps[step].why = found.reason
            needs.append(step)
        for secret in sorted(work.secrets | work.unknown_secrets):
            if not facts.secrets[secret]:
                known = settings.secrets.get(secret)
                time = (known.reissue, False) if known else "reissue_secret"
                issuer = known.issued_by if known else "the issuer"
                needs.append(self.add(f"secret {secret}", f"Get a new {secret} from {issuer}", time))
        for repository, copied in sorted(facts.images.items()):
            if not copied and repository in work.repositories:
                needs.append(self.add(f"image {repository}", f"Rebuild the image {repository}", "rebuild_image"))
        for key in sorted(work.objects & facts.edits):
            needs.append(self.add(f"edit {key}", f"Edit {key}", "edit_manifest", manual=True))
        return self.add(f"start {name}", f"Start {name}", "deploy_service", tuple(dict.fromkeys(needs)))

    def front_door(self, name: str) -> str | None:
        hosts = self.cluster.workloads[name].hosts
        if not hosts:
            return None
        needs = [f"start {name}"]
        if not all(self.facts.certificates.get(h) for h in hosts):
            needs.append(self.add("certificate", "Issue a certificate", "issue_certificate"))
            self.steps["certificate"].why = "The certificate exists only in the lost region."
        return self.add(f"dns {name}", f"Point {', '.join(sorted(hosts))} at the recovery region", "switch_dns", tuple(needs))


def build(
    facts: Facts, cluster: Cluster, settings: Settings, order: list[Promise]
) -> tuple[list[Step], dict[str, list[str]]]:
    """All steps, and for each promise the last steps it waits for. `order` is most urgent first."""
    builder = _Builder(facts, cluster, settings)
    builder.add("decide", "Declare the region lost and decide to fail over", "decide_to_fail_over", ())
    ends: dict[str, list[str]] = {}
    for promise in order:
        ends[promise.name] = [builder.service(name) for name in sorted(closure(cluster, promise.services))]
        ends[promise.name] += [d for name in promise.services if (d := builder.front_door(name))]
    steps = builder.steps
    for rank, promise in reversed(list(enumerate(order))):
        for key in upstream(steps, ends[promise.name]):
            steps[key].rank = rank
    return list(steps.values()), ends


def upstream(steps: dict[str, Step], keys: list[str]) -> set[str]:
    seen, todo = set(), list(keys)
    while todo:
        key = todo.pop()
        if key not in seen:
            seen.add(key)
            todo += steps[key].needs
    return seen


def run(steps: list[Step], people: int) -> list[Step]:
    by_key = {s.key: s for s in steps}
    followers: dict[str, list[str]] = {s.key: [] for s in steps}
    missing = {s.key: len(s.needs) for s in steps}
    for step in steps:
        for need in step.needs:
            followers[need].append(step.key)
    road: dict[str, int] = {}

    def length(key: str) -> int:
        if key not in road:
            step = by_key[key]
            road[key] = step.hands + step.wait + max((length(f) for f in followers[key]), default=0)
        return road[key]

    ready_at = {s.key: 0 for s in steps}
    waiting = [(0, s.key) for s in steps if not s.needs]
    ready: list[tuple[int, int, str]] = []
    free = [(0, person, "") for person in range(1, people + 1)]
    done: list[Step] = []
    while waiting or ready:
        clock = free[0][0]
        if not ready:
            clock = max(clock, waiting[0][0])
        while waiting and waiting[0][0] <= clock:
            _, key = heapq.heappop(waiting)
            step = by_key[key]
            if step.hands:
                heapq.heappush(ready, (step.rank, -length(key), key))
            else:
                _finish(step, ready_at[key], followers, missing, ready_at, waiting, by_key, done)
        if not ready:
            continue
        _, _, key = heapq.heappop(ready)
        step = by_key[key]
        at, step.person, last = heapq.heappop(free)
        start = max(at, ready_at[key])
        if at > ready_at[key]:
            step.held_by = last
        _finish(step, start, followers, missing, ready_at, waiting, by_key, done)
        heapq.heappush(free, (start + step.hands, step.person, key))
    return sorted(done, key=lambda s: (s.start, s.end, s.key))


def _finish(step, start, followers, missing, ready_at, waiting, by_key, done) -> None:
    step.start, step.end = start, start + step.hands + step.wait
    if not step.held_by and step.needs:
        step.held_by = max(step.needs, key=lambda n: by_key[n].end)
    done.append(step)
    for key in followers[step.key]:
        missing[key] -= 1
        ready_at[key] = max(ready_at[key], step.end)
        if not missing[key]:
            heapq.heappush(waiting, (ready_at[key], key))

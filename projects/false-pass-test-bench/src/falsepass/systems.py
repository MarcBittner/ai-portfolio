"""The systems a test is tried on: builds, systems that meet the requirement, systems that break it."""
from collections.abc import Iterable
from dataclasses import dataclass, replace

from .module import FRAME, PortSpec, QueueSpec, Spec
from .requirements import Reading

BUILDS = {
    "4.2.0": Spec(ports={"ATTITUDE": PortSpec(100, checked_at_frame_start=True),
                         "AIRDATA": PortSpec(40, checked_at_frame_start=True)},
                  queues={"COMMAND": QueueSpec(8)}, misses_consecutive=False, restart_ms=45, takeover_ms=260),
    "4.2.1": Spec(ports={"ATTITUDE": PortSpec(100), "AIRDATA": PortSpec(40)},
                  queues={"COMMAND": QueueSpec(7)}, restart_ms=45, takeover_ms=260),
    "4.2.2": Spec(ports={"ATTITUDE": PortSpec(100), "AIRDATA": PortSpec(40)},
                  queues={"COMMAND": QueueSpec(8)}, restart_ms=45, takeover_ms=260),
}
BUILD_NOTES = {
    "4.2.0": "Release candidate.",
    "4.2.1": "Changes the message age check and the health monitor counter.",
    "4.2.2": "Changes the queue buffer.",
}


@dataclass(frozen=True)
class System:
    name: str
    detail: str
    spec: Spec


def _apply(spec: Spec, r: Reading, pace: str) -> Spec:
    """Sets what requirement r fixes. Where r leaves room, `pace` picks the fast end, the middle or the slow end."""
    n = r.numbers

    def pick(low: int, high: int) -> int:
        return {"fast": low, "typical": (low + high) // 2, "slow": high}[pace]

    if r.kind == "age":
        return replace(spec, ports={**spec.ports, r.subject: PortSpec(n["last_valid"])})
    if r.kind == "queue":
        return replace(spec, queues={**spec.queues, r.subject: QueueSpec(n["depth"])})
    if r.kind == "overrun":
        return replace(spec, late_start=pick(0, n["limit"]))
    if r.kind == "misses":
        return replace(spec, misses=n["misses"], misses_consecutive="consecutive" in r.clauses)
    if r.kind == "restart":
        return replace(spec, restart_ms=pick(1, n["limit"]))
    return replace(spec, takeover_ms=pick(n["earliest"], n["latest"]))


def _meeting_all(readings: Iterable[Reading], focus: Reading, pace: str) -> Spec:
    spec = BUILDS["4.2.2"]
    for r in [*readings, focus]:  # focus last, so it wins if two requirements name the same port
        spec = _apply(spec, r, pace)
    return spec


def conforming(readings: Iterable[Reading], focus: Reading) -> list[System]:
    readings = list(readings)
    return [System(name, detail, _meeting_all(readings, focus, pace)) for name, detail, pace in (
        ("Typical", "Every time in the middle of what the requirements allow", "typical"),
        ("As fast as allowed", "Every time at the shortest the requirements allow", "fast"),
        ("As slow as allowed", "Every time at the longest the requirements allow", "slow"))]


def broken(readings: Iterable[Reading], focus: Reading) -> list[System]:
    good = _meeting_all(readings, focus, "typical")
    n, name = focus.numbers, focus.subject
    if focus.kind == "age":
        last = n["last_valid"]

        def port(title: str, detail: str, **kw) -> System:
            spec = PortSpec(**{"last_valid": last, **kw})
            return System(title, detail, replace(good, ports={**good.ports, name: spec}))
        return [
            port("Invalid 1 ms too early", f"Already INVALID at {last} ms", last_valid=last - 1),
            port("Invalid 1 ms too late", f"Still VALID at {last + 1} ms", last_valid=last + 1),
            port("Valid for twice as long", f"Still VALID at {last * 2} ms", last_valid=last * 2),
            port("Never marks data INVALID", "The age is not checked at all", last_valid=None),
            port("Reading resets the age", "Each read makes old data look new", reading_resets_age=True),
            port("Checks the age once per frame", f"Old data can look new for up to {FRAME} ms",
                 checked_at_frame_start=True)]
    if focus.kind == "queue":
        depth = n["depth"]

        def queue(title: str, detail: str, **kw) -> System:
            spec = QueueSpec(**{"depth": depth, **kw})
            return System(title, detail, replace(good, queues={**good.queues, name: spec}))
        found = [
            queue("One place too few", f"Holds {depth - 1} messages", depth=depth - 1),
            queue("One place too many", f"Holds {depth + 1} messages", depth=depth + 1),
            queue("Overwrites the oldest", f"Answers OK to message {depth + 1} and loses the first",
                  when_full="overwrite_oldest"),
            queue("Damages the newest", "Answers FULL, but writes over the last message", when_full="damage_newest"),
            queue("Loses it silently", f"Answers OK to message {depth + 1} and throws it away", when_full="drop")]
        if "order" in focus.clauses:
            found.append(queue("Newest first", "Delivers in the wrong order", newest_first=True))
        return found
    if focus.kind == "overrun":
        limit = n["limit"]
        return [
            System("Cut 1 ms too late", f"The next partition starts {limit + 1} ms late",
                   replace(good, late_start=limit + 1)),
            System("Never cut", "The overrun runs to its end", replace(good, late_start=None)),
            System("MAINT is not cut", "The limit works for the other partitions only",
                   replace(good, not_cut=frozenset({"MAINT"})))]
    if focus.kind == "misses":
        misses, consecutive = n["misses"], "consecutive" in focus.clauses
        found = [
            System("One miss too early", f"Restarts at miss {misses - 1}", replace(good, misses=misses - 1)),
            System("One miss too late", f"Restarts at miss {misses + 1}", replace(good, misses=misses + 1)),
            System("Never restarts", "Misses are counted and ignored", replace(good, misses=None)),
            System("Counts misses that are not in a row" if consecutive else "Counts only misses in a row",
                   "A met deadline does not start the count again" if consecutive
                   else "A met deadline starts the count again",
                   replace(good, misses_consecutive=not consecutive))]
        if "others" in focus.clauses:
            found.append(System("Restarts every partition", "Healthy partitions go down too",
                                replace(good, restart_everything=True)))
        return found
    if focus.kind == "restart":
        limit = n["limit"]
        return [
            System("1 ms too slow", f"Running after {limit + 1} ms", replace(good, restart_ms=limit + 1)),
            System("Twice as slow", f"Running after {limit * 2} ms", replace(good, restart_ms=limit * 2)),
            System("Never comes back", "Stays in STARTING", replace(good, restart_ms=None)),
            System("Ignores the command", "Keeps running and never restarts", replace(good, restart_ignored=True))]
    first, last = n["earliest"], n["latest"]
    return [
        System("1 ms too early", f"Takes control after {first - 1} ms", replace(good, takeover_ms=first - 1)),
        System("1 ms too late", f"Takes control after {last + 1} ms", replace(good, takeover_ms=last + 1)),
        System("Never takes control", "The lost heartbeat goes unnoticed", replace(good, takeover_ms=None)),
        System("Adds short gaps together", f"Two gaps shorter than {first} ms cause a takeover",
               replace(good, takeover_ms=first, gaps_add_up=True))]

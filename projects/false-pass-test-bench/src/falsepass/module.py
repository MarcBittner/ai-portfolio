"""The bench: a partitioned flight module simulated in whole milliseconds.

`Spec` says how one particular system behaves. The same simulator plays the build under test,
systems that meet a requirement and systems that break it.
"""
from collections import deque
from dataclasses import dataclass, field

FRAME = 20
WINDOWS = {"FLIGHT": (0, 8), "DISPLAY": (8, 14), "MAINT": (14, 20)}
PARTITIONS = tuple(WINDOWS)
MAX_BENCH_MS = 60_000
LOG_LINES = 40


class BenchError(Exception):
    """The test asked for something the bench cannot do."""


class NotInBuild(BenchError):
    pass


class TooMuchWork(Exception):
    pass


@dataclass
class Budget:
    left: int = 800_000

    def spend(self) -> None:
        self.left -= 1
        if self.left < 0:
            raise TooMuchWork("These tests ask for too much work in one run. Use fewer tests or shorter waits.")


@dataclass(frozen=True)
class PortSpec:
    last_valid: int | None  # None: data never goes stale
    reading_resets_age: bool = False
    checked_at_frame_start: bool = False


@dataclass(frozen=True)
class QueueSpec:
    depth: int
    when_full: str = "refuse"  # or overwrite_oldest, damage_newest, drop
    newest_first: bool = False


@dataclass(frozen=True)
class Spec:
    ports: dict[str, PortSpec] = field(default_factory=dict)
    queues: dict[str, QueueSpec] = field(default_factory=dict)
    late_start: int | None = 1  # None: an overrun is never cut
    not_cut: frozenset[str] = frozenset()
    misses: int | None = 3
    misses_consecutive: bool = True
    restart_everything: bool = False
    restart_ms: int | None = 30
    restart_ignored: bool = False
    takeover_ms: int | None = 275
    gaps_add_up: bool = False


@dataclass(frozen=True)
class Message:
    value: int | None
    status: str


def _whole(value, name: str, low: int = 0) -> int:
    if type(value) is not int:
        raise BenchError(f"{name} must be a whole number, not {value!r}")
    if value < low:
        raise BenchError(f"{name} must be {low} or more, not {value}")
    return value


def _partition(name) -> str:
    if name not in PARTITIONS:
        raise BenchError(f"the module has no partition {name!r}; it has {', '.join(PARTITIONS)}")
    return name


class Bench:
    def __init__(self, spec: Spec, budget: Budget | None = None):
        self._spec = spec
        self._budget = budget or Budget()
        self._used_ms = 0
        self._log: deque[tuple[int, str]] = deque(maxlen=LOG_LINES)
        self._power_up()

    def _power_up(self) -> None:
        self._t = 0
        self._cpu_held_until = 0
        self._waiting: dict[str, int] = {}
        self._delay = dict.fromkeys(PARTITIONS, 0)
        self._overrun = dict.fromkeys(PARTITIONS, 0)
        self._missing: set[str] = set()
        self._miss_count = dict.fromkeys(PARTITIONS, 0)
        self._restarts = dict.fromkeys(PARTITIONS, 0)
        self._ready_at: dict[str, int | None] = {}
        self._port: dict[str, tuple[int, int]] = {}
        self._queue: dict[str, deque] = {name: deque() for name in self._spec.queues}
        self._silent_since: int | None = None
        self._silence_before = 0
        self._took_over_after: int | None = None

    def _note(self, text: str) -> None:
        self._log.append((self._t, text))

    # What a test may call. Everything public here is part of the test language.

    def reset(self) -> None:
        self._power_up()
        self._note("power-on reset")

    def now(self) -> int:
        return self._t

    def wait(self, ms: int) -> None:
        self._advance(_whole(ms, "ms"))

    def frames(self, count: int = 1) -> None:
        count = _whole(count, "count")
        if count:
            self._advance(count * FRAME - self._t % FRAME)

    def overrun(self, partition: str, ms: int) -> None:
        self._overrun[_partition(partition)] = _whole(ms, "ms", 1)
        self._note(f"{partition} will need {ms} ms more than its next window")

    def start_delay(self, partition: str) -> int:
        delay = self._delay[_partition(partition)]
        self._note(f"worst start delay of {partition}: {delay} ms")
        return delay

    def miss_deadline(self, partition: str, times: int = 1) -> None:
        _partition(partition)
        for _ in range(_whole(times, "times", 1)):
            if self._starting(partition):
                self._note(f"{partition} is still starting, so it has no deadline to miss")
            else:
                self._missing.add(partition)
            self.frames(1)

    def restart(self, partition: str) -> None:
        self._note(f"command: restart {_partition(partition)}")
        if self._spec.restart_ignored:
            self._note(f"{partition} ignores the command and keeps running")
        else:
            self._do_restart(partition)

    def restarts(self, partition: str) -> int:
        count = self._restarts[_partition(partition)]
        self._note(f"restart count of {partition}: {count}")
        return count

    def state(self, partition: str) -> str:
        state = "STARTING" if self._starting(_partition(partition)) else "RUNNING"
        self._note(f"state of {partition}: {state}")
        return state

    def write(self, port: str, value: int) -> None:
        self._find(port, self._spec.ports, "port")
        self._port[port] = (_whole(value, "value", -(10**9)), self._t)
        self._note(f"write {port} = {value}")

    def read(self, port: str) -> Message:
        spec = self._find(port, self._spec.ports, "port")
        if port not in self._port:
            self._note(f"read {port}: EMPTY")
            return Message(None, "EMPTY")
        value, written = self._port[port]
        checked = self._t - self._t % FRAME if spec.checked_at_frame_start else self._t
        valid = spec.last_valid is None or max(0, checked - written) <= spec.last_valid
        status = "VALID" if valid else "INVALID"
        self._note(f"read {port}: {value}, {status}, {self._t - written} ms after the last "
                   + ("write or read" if spec.reading_resets_age else "write"))
        if spec.reading_resets_age:
            self._port[port] = (value, self._t)
        return Message(value, status)

    def send(self, queue: str, value: int) -> str:
        spec = self._find(queue, self._spec.queues, "queue")
        items = self._queue[queue]
        _whole(value, "value", -(10**9))
        answer = "OK"
        if len(items) < spec.depth:
            items.append(value)
        elif spec.when_full == "overwrite_oldest":
            items.popleft()
            items.append(value)
        elif spec.when_full != "drop":
            answer = "FULL"
            if spec.when_full == "damage_newest":
                items[-1] = value
        self._note(f"send {value} to {queue}: {answer}, {len(items)} held")
        return answer

    def receive(self, queue: str) -> int | None:
        spec = self._find(queue, self._spec.queues, "queue")
        items = self._queue[queue]
        value = None if not items else items.pop() if spec.newest_first else items.popleft()
        self._note(f"receive from {queue}: {'nothing' if value is None else value}")
        return value

    def stop_heartbeat(self) -> None:
        if self._silent_since is None:
            self._silent_since = self._t
            self._note("last heartbeat from PRIMARY")

    def resume_heartbeat(self) -> None:
        if self._silent_since is not None:
            gap = self._t - self._silent_since
            self._silence_before += gap
            self._silent_since = None
            self._note(f"heartbeat is back after {gap} ms")

    def active_channel(self) -> str:
        channel = "PRIMARY" if self._took_over_after is None else "STANDBY"
        self._note(f"channel in control: {channel}")
        return channel

    def takeover_ms(self) -> int | None:
        self._note(f"takeover time: {self._took_over_after}")
        return self._took_over_after

    # The module itself.

    @staticmethod
    def _find(name, known: dict, thing: str):
        if not isinstance(name, str):
            raise BenchError(f"name the {thing} in quotes, not {name!r}")
        if name not in known:
            has = ", ".join(known) or "none"
            raise NotInBuild(f"the module has no {thing} {name!r}; it has: {has}")
        return known[name]

    def _starting(self, partition: str) -> bool:
        return partition in self._ready_at

    def _do_restart(self, partition: str) -> None:
        self._restarts[partition] += 1
        self._miss_count[partition] = 0
        self._missing.discard(partition)
        self._ready_at[partition] = None if self._spec.restart_ms is None else self._t + self._spec.restart_ms
        self._note(f"{partition} goes down for a restart")

    def _advance(self, ms: int) -> None:
        self._used_ms += ms
        if self._used_ms > MAX_BENCH_MS:
            raise BenchError(f"one test may use at most {MAX_BENCH_MS // 1000} s of bench time")
        end = self._t + ms
        while self._t < end:
            self._budget.spend()
            self._t = min(self._next_event(), end)
            self._settle()

    def _next_event(self) -> int:
        in_frame = self._t % FRAME
        times = [self._t - in_frame + min(stop for _, stop in WINDOWS.values() if stop > in_frame)]
        times += [t for t in self._ready_at.values() if t is not None]
        if self._waiting:
            times.append(self._cpu_held_until)
        due = self._takeover_due()
        if due is not None:
            times.append(due)
        return min(t for t in times if t > self._t)

    def _takeover_due(self) -> int | None:
        if self._silent_since is None or self._took_over_after is not None or self._spec.takeover_ms is None:
            return None
        head_start = self._silence_before if self._spec.gaps_add_up else 0
        return max(self._t, self._silent_since + self._spec.takeover_ms - head_start)

    def _settle(self) -> None:
        for partition, ready in list(self._ready_at.items()):
            if ready is not None and ready <= self._t:
                del self._ready_at[partition]
                self._note(f"{partition} is running again")
        if self._waiting and self._t >= self._cpu_held_until:
            for partition, since in self._waiting.items():
                self._started(partition, self._t - since)
            self._waiting.clear()
        in_frame = self._t % FRAME
        if in_frame == 0:
            self._check_deadlines()
        for partition, (_, stop) in WINDOWS.items():
            if stop % FRAME == in_frame:
                self._end_window(partition)
        if self._takeover_due() == self._t:
            self._took_over_after = self._t - self._silent_since
            self._note(f"STANDBY takes control {self._took_over_after} ms after the last heartbeat")

    def _started(self, partition: str, delay: int) -> None:
        self._delay[partition] = max(self._delay[partition], delay)
        if delay:
            self._note(f"{partition} starts {delay} ms late")

    def _end_window(self, partition: str) -> None:
        wanted = 0 if self._starting(partition) else self._overrun[partition]
        if wanted:
            self._overrun[partition] = 0
            cut = None if partition in self._spec.not_cut else self._spec.late_start
            held = wanted if cut is None else min(wanted, cut)
            self._cpu_held_until = max(self._cpu_held_until, self._t + held)
            self._note(f"{partition} overruns its window and holds the CPU for {held} ms")
        following = PARTITIONS[(PARTITIONS.index(partition) + 1) % len(PARTITIONS)]
        if self._t < self._cpu_held_until:
            self._waiting.setdefault(following, self._t)

    def _check_deadlines(self) -> None:
        limit = self._spec.misses
        for partition in PARTITIONS:
            if self._starting(partition):
                continue
            if partition not in self._missing:
                if self._spec.misses_consecutive:
                    self._miss_count[partition] = 0
                continue
            self._missing.discard(partition)
            self._miss_count[partition] += 1
            self._note(f"{partition} missed its deadline, count {self._miss_count[partition]}")
            if limit is not None and self._miss_count[partition] >= limit:
                everything = self._spec.restart_everything
                self._note(f"health monitor restarts {'every partition' if everything else partition}")
                for p in PARTITIONS if everything else (partition,):
                    self._do_restart(p)

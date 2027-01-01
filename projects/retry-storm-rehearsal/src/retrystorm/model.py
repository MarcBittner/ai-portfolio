"""What the rehearsal knows about the system, and what can happen to it."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Client:
    """The caller outside the cluster. Its retries are in no manifest."""

    tries: int = 3
    timeout: float = 30.0
    backoff: float = 0.5


@dataclass(frozen=True)
class Hop:
    """One proxy that sends the call on, with its own timeouts and retries."""

    name: str
    tries: int = 1
    per_try: float | None = None
    timeout: float | None = None
    retry_timeout: bool = False
    retry_status: bool = False
    retry_reset: bool = False
    backoff: float = 0.025


@dataclass(frozen=True)
class Pool:
    """The pods at the end of the chain. They finish work even when the caller has left."""

    pods: int
    slots_per_pod: int
    service_s: float
    backlog_per_pod: int = 2048
    conn_limit: int | None = None
    pending_limit: int | None = None
    retry_limit: int | None = None

    @property
    def slots(self) -> int:
        return self.pods * self.slots_per_pod

    @property
    def capacity(self) -> float:
        return round(self.slots / self.service_s, 6)


@dataclass(frozen=True)
class System:
    rate: float
    client: Client
    hops: list[Hop]
    pool: Pool
    good_within: float = 5.0


@dataclass(frozen=True)
class Trigger:
    kind: Literal["slow", "pods", "spike"]
    factor: float = 4.0
    seconds: float = 45.0


@dataclass(frozen=True)
class Action:
    """What the person on call does, `at` seconds after the trigger has ended."""

    kind: Literal["wait", "shed", "restart", "roll", "scale"]
    at: float = 120.0
    share: float = 0.0
    seconds: float = 0.0
    pods: int = 0
    ready_s: float = 30.0


@dataclass
class Bucket:
    """Requests by the second they arrived in, calls by the second they reached the pool."""

    start: float
    arrived: float = 0
    good: float = 0
    bad: float = 0
    calls: float = 0
    waiting: float = 0


@dataclass
class Outcome:
    recovered: bool
    recovery_s: float | None
    trigger_end: float
    bad: float
    buckets: list[Bucket] = field(default_factory=list)

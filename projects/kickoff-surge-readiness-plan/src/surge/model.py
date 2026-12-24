from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from math import ceil

TICK = 15  # seconds, the autoscaler's own sync period
SIGNALS = ("games", "viewers", "starts", "tickets", "scans")
UNITS = {"games": "live games", "viewers": "viewers", "starts": "playback starts a minute",
         "tickets": "ticket sales a minute", "scans": "gate scans a minute"}


class InputError(ValueError):
    def __init__(self, file: str, message: str, line: int | None = None):
        super().__init__(message)
        self.file, self.message, self.line = file, message, line


@dataclass(frozen=True)
class Wave:
    """Games that kick off together. `at` is minutes after midnight of the event day in the plan's time zone."""
    at: int
    label: str
    games: int
    viewers: int
    tickets: int


@dataclass(frozen=True)
class Floor:
    start: int
    end: int
    replicas: int


@dataclass(frozen=True)
class Rate:
    kind: str  # Pods or Percent
    value: int
    period: int


DEFAULT_RATES = (Rate("Percent", 100, 15), Rate("Pods", 4, 15))


@dataclass(frozen=True)
class Service:
    name: str
    cls: str
    priority: int
    signal: str | None
    per_pod: float
    ready_s: int
    cpu: int  # requested millicores
    burst: float  # CPU limit divided by CPU request
    min: int
    max: int
    target: float
    scaler: str = "HPA"  # HPA, KEDA or none
    rates: tuple[Rate, ...] = DEFAULT_RATES
    select: str = "Max"
    up_window: int = 0
    down_window: int = 300
    db: str | None = None
    pool: int = 0
    pool_needed: int = 0
    slo: float | None = None
    used_minutes: float = 0
    preempts: bool = False
    floors: tuple[Floor, ...] = ()
    paused: bool = False

    @property
    def budget_left(self) -> float:
        """Bad minutes the 28-day objective still allows."""
        if self.slo is None:
            return 0.0
        return max(0.0, (100 - self.slo) / 100 * 28 * 1440 - self.used_minutes)


@dataclass(frozen=True)
class Cluster:
    name: str
    instance: str
    node_vcpu: int
    node_min: int
    node_max: int
    quota: int


@dataclass(frozen=True)
class Database:
    name: str
    max_connections: int
    ceiling: int


@dataclass(frozen=True)
class Lever:
    owner: str
    hours: int = 0
    days: int = 0


@dataclass(frozen=True)
class Policy:
    time_zone: str
    freeze_hours: float
    headroom: float
    usd_per_vcpu_hour: float
    vcpu_elsewhere: int
    vcpu_reserved_per_node: float
    node_ready_s: int
    db_reserved: int
    spend_share: dict[str, float] = field(hash=False)
    pausable: tuple[str, ...]
    levers: dict[str, Lever] = field(hash=False)


@dataclass(frozen=True)
class World:
    day: date
    waves: tuple[Wave, ...]
    services: tuple[Service, ...]
    cluster: Cluster
    databases: tuple[Database, ...]
    policy: Policy

    def service(self, name: str) -> Service:
        return next(s for s in self.services if s.name == name)

    def node_limit(self) -> int:
        c = self.cluster
        return min(c.node_max, max(0, c.quota - self.policy.vcpu_elsewhere) // c.node_vcpu)

    def node_millicores(self) -> int:
        return round((self.cluster.node_vcpu - self.policy.vcpu_reserved_per_node) * 1000)

    def pausable(self, s: Service) -> bool:
        return s.cls in self.policy.pausable and s.signal is None

    def allowed(self, s: Service) -> float:
        return s.budget_left * self.policy.spend_share.get(s.cls, 0.0)


def up(x: float) -> int:
    """ceil that does not turn 3.0000000001 into 4."""
    return ceil(x - 1e-9)


def clock(minute: int) -> str:
    m = int(minute) % 1440
    return f"{(m // 60 - 1) % 12 + 1}:{m % 60:02d} {'am' if m < 720 else 'pm'}"


def day_label(d: date | datetime) -> str:
    return f"{d:%a} {d.day} {d:%b}"

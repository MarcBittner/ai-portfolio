"""What the check knows about a cluster, a planned change and the speed of a broker."""
import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Broker:
    id: int
    pod: str
    node: str
    group: str | None
    zone: str
    pdbs: tuple[str, ...] = ()
    local_volume: bool = False
    grace_s: int | None = None


@dataclass(frozen=True)
class Partition:
    topic: str
    index: int
    replicas: tuple[int, ...]
    isr: tuple[int, ...]
    min_isr: int


@dataclass(frozen=True)
class Group:
    name: str
    address: str
    action: str = "roll"  # roll, replace (deleted, then built), replace_after (built first), remove
    max_unavailable: int = 1
    force: bool = False
    strategy: str = "DEFAULT"
    after: tuple[str, ...] = ()
    change: str = ""
    nodes: int = 0


@dataclass(frozen=True)
class Pdb:
    name: str
    field: str  # maxUnavailable or minAvailable
    value: int | str
    others: int = 0  # Ready pods it also selects that are no brokers

    def allowed(self, healthy: int, expected: int) -> int:
        healthy, expected = healthy + self.others, expected + self.others
        n = math.ceil(int(self.value[:-1]) * expected / 100) if isinstance(self.value, str) else self.value
        desired = n if self.field == "minAvailable" else max(0, expected - n)
        return max(0, healthy - desired)


@dataclass
class Cluster:
    brokers: list[Broker]
    partitions: list[Partition]
    groups: list[Group]
    pdbs: list[Pdb] = field(default_factory=list)
    rates: dict[str, float] = field(default_factory=dict)  # MB/s produced, by topic
    notes: list[str] = field(default_factory=list)
    creates_group: bool = False
    namespace: str = "kafka"
    selector: dict[str, str] = field(default_factory=dict)  # labels that all broker pods share
    blockers: list[str] = field(default_factory=list)  # faults that stand before the roll begins

    @property
    def moving(self) -> list[Broker]:
        names = {g.name for g in self.groups}
        return [b for b in self.brokers if b.group in names]


@dataclass(frozen=True)
class Params:
    stop_s: float = 45
    start_s: float = 105
    catchup_mbps: float = 125
    load_pct: float = 100
    delivery_timeout_s: float = 120
    slo_pct: float = 99.9
    budget_used_pct: float = 0
    drain_timeout_s: float = 900
    settle_s: float = 60
    delete_timeout_s: float = 300
    launch_s: float = 180


LEVERS = ("add_pdb", "wait_isr", "serial", "one_node", "no_force", "fix_topics")

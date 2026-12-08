"""Synthetic multi-tenant worker fleets. Prices and start times are illustrative assumptions, not any provider's."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tenant:
    name: str
    trusted: bool
    rate: float  # tasks per second
    duration: int  # seconds
    slo: int  # p95 schedule-to-start, seconds
    burst: tuple[int, int, float] | None = None  # start, end, multiplier


@dataclass(frozen=True)
class Policy:
    min_workers: int
    max_workers: int
    backlog_per_worker: int
    warm_pool: int
    spot_share: float
    isolation: str
    sharing: str
    tenant_cap: float
    checkpoint: bool


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    kind: str  # cpu | gpu
    tenants: tuple[Tenant, ...]
    current: Policy
    quota: int
    budget_per_hour: float
    goal: str
    reclaims: tuple[tuple[int, float], ...] = ()  # time, share of spot workers taken
    horizon: int = 900
    seed: int = 7


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (
    Scenario(
        "agent-burst", "Agent burst on a shared pool", "A coding-agent tenant jumps to 6x for five minutes and starves two quiet tenants.", "cpu",
        (Tenant("agent-sandboxes", False, 0.4, 40, 20, (180, 480, 6.0)), Tenant("checkout-flows", True, 0.8, 6, 5), Tenant("doc-indexer", True, 0.3, 30, 30)),
        Policy(10, 60, 8, 0, 0.0, "microvm", "none", 1.0, False), quota=160, budget_per_hour=45.0,
        goal="Meet every tenant's start-latency SLO through the burst without raising cost more than needed.",
        reclaims=((420, 0.4),)),
    Scenario(
        "spot-reclaim", "Spot reclaim during long tasks", "Cheap spot capacity is taken back mid-run. Long activities restart from zero.", "cpu",
        (Tenant("video-transcode", True, 0.35, 150, 30), Tenant("report-builds", True, 0.4, 45, 30)),
        Policy(40, 90, 2, 0, 0.75, "container", "none", 1.0, False), quota=140, budget_per_hour=30.0,
        goal="Keep the spot discount where it is safe, and stop losing work when instances are reclaimed.", reclaims=((300, 0.7), (600, 0.5))),
    Scenario(
        "gpu-inference", "Accelerated pool, mixed trust", "Two inference tenants and an untrusted fine-tune job share GPU workers.", "gpu",
        (Tenant("chat-inference", True, 0.5, 8, 10, (300, 600, 3.0)), Tenant("embed-batch", True, 0.3, 12, 60), Tenant("user-finetunes", False, 0.02, 200, 90)),
        Policy(10, 24, 4, 0, 0.0, "microvm", "none", 1.0, False), quota=48, budget_per_hour=130.0,
        goal="Hold inference start latency during the peak and raise goodput on the accelerators.",
        reclaims=((450, 0.5),)),
    Scenario(
        "quota-wall", "Demand above quota", "A launch triples load and the region quota cannot absorb it. The right answer is to say so.", "cpu",
        (Tenant("agent-sandboxes", False, 1.5, 60, 20, (120, 800, 3.0)), Tenant("checkout-flows", True, 0.8, 6, 5)),
        Policy(30, 80, 4, 4, 0.0, "microvm", "none", 1.0, False), quota=100, budget_per_hour=30.0,
        goal="Meet every SLO inside the current quota.", reclaims=((420, 0.4),)),
)}

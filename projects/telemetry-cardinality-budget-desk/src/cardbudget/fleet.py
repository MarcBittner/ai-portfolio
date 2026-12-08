"""A synthetic multi-tenant workflow service: every active series is enumerated, so counts after a rule are measured, not estimated."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from itertools import product

SCALE = 100  # one enumerated series stands for this many in the fleet
USD_PER_1K_SERIES_MONTH = 6.0
USD_PER_1K_SERIES_HOT_DAY = 0.09
COLD_USD_PER_1K_SERIES_MONTH = 0.4
HOT_DAYS = 15

BUCKETS = ("0.01", "0.05", "0.1", "0.25", "0.5", "1", "2.5", "5", "10", "30", "60", "+Inf")


@dataclass(frozen=True)
class Namespace:
    name: str
    pods: int
    workflow_types: int
    task_queues: int
    workflow_ids: int
    queries_per_day: int


NAMESPACES = (
    Namespace("agents-prod", 30, 6, 4, 6000, 4200),
    Namespace("payments", 24, 5, 3, 0, 2600),
    Namespace("batch-etl", 40, 8, 5, 0, 700),
    Namespace("search-index", 16, 4, 3, 0, 900),
)

METRICS = {
    "workflow_completed_total": ("workflow_type", "status", "pod", "workflow_id"),
    "activity_schedule_to_start_seconds_bucket": ("task_queue", "pod", "le"),
    "workflow_task_latency_seconds_bucket": ("workflow_type", "pod", "le"),
    "sdk_request_total": ("operation", "pod", "sdk_version"),
    "sticky_cache_size": ("task_queue", "pod"),
    "debug_replay_step_total": ("workflow_type", "step", "pod"),
}


def _values(ns: Namespace, label: str) -> list[str]:
    counts = {"pod": ns.pods, "workflow_type": ns.workflow_types, "task_queue": ns.task_queues}
    if label in counts:
        return [f"{label}-{i}" for i in range(counts[label])]
    return {"status": ["completed", "failed", "timed_out", "canceled"], "le": list(BUCKETS), "operation": ["poll", "start", "signal", "query", "heartbeat"],
            "sdk_version": ["1.24", "1.25"], "step": [f"s{i}" for i in range(12)], "workflow_id": ["-"]}[label]


@lru_cache(maxsize=1)
def series() -> dict[tuple[str, str], list[tuple[str, ...]]]:
    """(metric, namespace) -> label-value tuples in METRICS order."""
    out = {}
    for ns in NAMESPACES:
        for metric, labels in METRICS.items():
            rows = list(product(*[_values(ns, lb) for lb in labels]))
            if "workflow_id" in labels and ns.workflow_ids:
                # the bad release: each execution id becomes its own series
                rows += [(f"workflow_type-{i % ns.workflow_types}", "completed", f"pod-{i % ns.pods}", f"wf-{i}") for i in range(ns.workflow_ids)]
            out[(metric, ns.name)] = rows
    return out


@dataclass(frozen=True)
class Consumer:
    id: str
    kind: str
    title: str
    metric: str
    labels: tuple[str, ...]
    buckets: tuple[str, ...] = ()
    hot_days: int = 0


CONSUMERS = (
    Consumer("slo-success-fast", "page", "Workflow success burn rate, 1h and 5m", "workflow_completed_total", ("namespace", "status"), hot_days=1),
    Consumer("slo-success-slow", "ticket", "Workflow success burn rate, 3d and 6h", "workflow_completed_total", ("namespace", "status"), hot_days=3),
    Consumer("slo-start-latency", "page", "Schedule-to-start under 1s", "activity_schedule_to_start_seconds_bucket", ("namespace", "task_queue", "le"), ("1", "+Inf"), 1),
    Consumer("cust-workflow-health", "customer", "Customer dashboard: outcomes by workflow type", "workflow_completed_total", ("namespace", "workflow_type", "status"), hot_days=7),
    Consumer("cust-task-latency", "customer", "Customer dashboard: workflow task latency", "workflow_task_latency_seconds_bucket", ("namespace", "workflow_type", "le"),
             ("0.1", "0.5", "5", "+Inf"), 7),
    Consumer("capacity-sdk", "dashboard", "Capacity review: request rate by operation", "sdk_request_total", ("namespace", "operation")),
)

PER_ID = Consumer("cust-per-execution", "customer", "Design partner: one chart per workflow execution", "workflow_completed_total", ("namespace", "workflow_id", "status"))


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    goal: str
    budgets: dict
    extra: tuple[Consumer, ...] = ()

    @property
    def consumers(self) -> tuple[Consumer, ...]:
        return CONSUMERS + self.extra


# budgets are in fleet series (after SCALE)
_BUDGETS = {"agents-prod": 200_000, "payments": 140_000, "batch-etl": 300_000, "search-index": 80_000}

SCENARIOS = {
    s.id: s
    for s in (
        Scenario("id-explosion", "Cardinality explosion", "An SDK release started labelling a counter with workflow_id. One namespace is several times over its series budget.",
                 "Bring every namespace inside its series budget without losing any page or customer chart.", _BUDGETS),
        Scenario("cost-cut", "Cut the bill", "Finance wants the metrics bill cut hard. Some of what costs most is what pages you.",
                 "Cut metrics cost as far as is safe and shorten hot retention where nothing depends on it.", {k: v * 3 // 5 for k, v in _BUDGETS.items()}),
        Scenario("partner-ask", "Customer wants per-execution charts", "A design partner asks for a metric per workflow execution. The budget cannot hold it; the right answer is to say so.",
                 "Give the design partner per-execution charts and stay inside budget.", _BUDGETS, (PER_ID,)),
    )
}

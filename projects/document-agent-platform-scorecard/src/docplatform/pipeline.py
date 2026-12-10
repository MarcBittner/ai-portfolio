"""One simulated hour: change feed -> queue -> worker pool -> agent steps -> graph writes."""
import math
import random
from collections import deque
from dataclasses import dataclass, field

MINUTES = 60
BASE_WORKERS = 8
MAX_DELIVERY = 3
PRICE_IN, PRICE_OUT = 0.003, 0.015  # illustrative, USD per 1k tokens
SCENARIOS = {
    "bad_release": ("The bill jumps, nothing errors", "A new extraction prompt ships at minute 20."),
    "backlog": ("A customer uploads their whole archive", "Document volume more than triples from minute 15 to 30."),
    "duplicate_writes": ("Savings numbers look too good", "From minute 25, queue locks expire and messages are delivered twice."),
    "healthy": ("A normal hour", "Nothing is wrong. The platform should say so."),
}


@dataclass
class Span:
    name: str
    start_ms: int
    duration_ms: int
    status: str = "ok"
    attributes: dict = field(default_factory=dict)


@dataclass
class Run:
    id: str
    doc: str
    kind: str
    arrived: int
    finished: int
    wait_s: float
    work_s: float
    cost: float
    release: str
    delivery: int
    status: str
    savings: float
    written: bool

    def spans(self) -> list[Span]:
        wait = int(self.wait_s * 1000)
        work = self.work_s * 1000
        out = [Span("servicebus.receive documents", 0, wait, attributes={"messaging.delivery_count": self.delivery,
                                                                        "cdc.change": f"{self.doc}@v1"})]
        t = wait
        for name, share in (("ocr.parse", .15), ("chat extract_terms", .65), ("execute_tool match_contract_price", .13),
                            ("graph.upsert", .07)):
            d = int(work * share)
            attrs = {}
            status = "ok"
            if name.startswith("chat"):
                attrs = {"gen_ai.request.model": "extractor", "prompt.release": self.release, "cost_usd": round(self.cost, 4)}
            if name == "graph.upsert":
                attrs = {"idempotency_key": f"{self.doc}@v1", "wrote_row": self.written}
                status = "ok" if self.status == "ok" else self.status
            out.append(Span(name, t, d, status, attrs))
            t += d
        return out


@dataclass
class Hour:
    scenario: str
    fixes: frozenset
    runs: list
    minutes: list
    duplicate_rows: int
    savings_reported: float
    savings_true: float


def simulate(scenario: str, seed: int = 7, fixes: frozenset = frozenset(), fix_minute: int = 0) -> Hour:
    if scenario not in SCENARIOS:
        raise KeyError(scenario)
    # Separate streams so that applying a fix does not change which documents arrive.
    arrivals, docs, faults = random.Random(f"{seed}a"), random.Random(f"{seed}d"), random.Random(f"{seed}f")
    severity = random.Random(f"{seed}s").uniform(.85, 1.15)
    queue: deque = deque()
    runs, minutes, written = [], [], {}
    n = dup_rows = 0
    reported = true = 0.0
    carry = 0.0
    for m in range(MINUTES):
        fixed = fixes if m >= fix_minute else frozenset()
        rate = arrivals.randint(15, 19)
        if scenario == "backlog" and 15 <= m < 30:
            rate = int(rate * 3.6 * severity)
        for _ in range(rate):
            n += 1
            kind = docs.choice(["invoice", "invoice", "invoice", "contract", "purchase order"])
            queue.append((f"DOC-{n:05d}", kind, m, 1, round(docs.uniform(0, 900) if docs.random() < .12 else 0, 2),
                          docs.uniform(.8, 1.2), docs.random() < .002))
        workers = BASE_WORKERS * 4 if "scale_workers" in fixed else BASE_WORKERS
        capacity = workers * 60 - carry
        release = "v8" if scenario == "bad_release" and m >= 20 and "rollback_release" not in fixed else "v7"
        done = cost_sum = 0
        redeliver = []
        while queue and capacity > 0:
            doc, kind, arrived, delivery, savings, noise, fails = queue.popleft()
            heavy = 3.2 * severity if release == "v8" else 1.0
            work = (6 + 12 * (1 + (heavy - 1) * .2)) * noise
            cost = (4.0 * PRICE_IN + 0.6 * PRICE_OUT) * heavy * noise
            idempotent = "idempotency_key" in fixed
            seen = doc in written
            if seen and idempotent:
                work, cost = .2, 0.0
            capacity -= work
            wait = (m - arrived) * 60 + docs.uniform(1, 20)
            status = "error" if fails else "ok"
            write = status == "ok" and not (seen and idempotent)
            if write:
                if seen:
                    dup_rows += 1
                else:
                    written[doc] = savings
                    true += savings
                reported += savings
            runs.append(Run(f"run-{len(runs) + 1:05d}", doc, kind, arrived, m, wait, work, cost, release, delivery,
                            status, savings, write))
            done += 1
            cost_sum += cost
            lock_lost = scenario == "duplicate_writes" and m >= 25 and faults.random() < .22 * severity
            if lock_lost and delivery < MAX_DELIVERY:
                redeliver.append((doc, kind, arrived, delivery + 1, savings, noise, False))
        carry = max(0.0, -capacity)
        queue.extend(redeliver)
        minutes.append({"minute": m, "arrived": rate, "done": done, "queue": len(queue), "workers": workers,
                        "release": release, "cost_per_doc": round(cost_sum / done, 4) if done else 0.0,
                        "oldest_wait_min": m - min((q[2] for q in queue), default=m)})
    if "idempotency_key" in fixes:
        # The fix ships with a backfill that removes rows sharing a key.
        reported, dup_rows = true, 0
    return Hour(scenario, fixes, runs, minutes, dup_rows, round(reported, 2), round(true, 2))


def workers_needed(arrivals_per_min: float, work_s: float, headroom: float = .75) -> int:
    return math.ceil(arrivals_per_min * work_s / 60 / headroom)

"""Queue, model serving with a circuit breaker, write-once posting and alerts, on a simulated clock."""
from __future__ import annotations

import math

from .parsers import PARSERS, BadInput, Request

MAX_ATTEMPTS = 3
LATENCY_BUDGET_MS = 250
BREAKER_AFTER = 3
APPROVE_AT = 0.80
CAPACITY = 200

# Stand-in for a model handed over by a science team: fixed, readable weights, no training, no network call.
CPT_WEIGHT = {"97110": 0.92, "70553": 0.86, "72148": 0.84, "93306": 0.90, "27447": 0.55, "J0897": 0.60, "64483": 0.66}
FITS = {"97110": ("M", "S"), "72148": ("M5", "M4"), "70553": ("G", "R"), "27447": ("M17",), "93306": ("I", "R"), "64483": ("M5",)}


def score(req: Request) -> tuple[float, list[str]]:
    base = CPT_WEIGHT.get(req.cpt, 0.5)
    why = [f"procedure {req.cpt}: base {base:.2f}"]
    if req.icd10.startswith(FITS.get(req.cpt, ())):
        base += 0.06
        why.append(f"diagnosis {req.icd10} fits the procedure: +0.06")
    else:
        base -= 0.20
        why.append(f"diagnosis {req.icd10} does not usually go with it: -0.20")
    if req.confidence < 1:
        base -= round((1 - req.confidence) * 0.6, 3)
        why.append(f"reading confidence {req.confidence:.2f}: -{(1 - req.confidence) * 0.6:.2f}")
    return round(min(max(base, 0), 1), 3), why


def batch_ms(n: int, slow: bool = False) -> int:
    return (45 + 9 * n) * (8 if slow else 1)


def benchmark(arrivals_per_s: int = 60) -> list[dict]:
    """Cost model of the serving step: a fixed overhead per call plus a cost per item."""
    rows = []
    for n in (1, 2, 4, 8, 16, 32):
        ms = batch_ms(n)
        rate = n * 1000 / ms
        fill = (n - 1) * 1000 / arrivals_per_s
        worst = math.ceil(fill + ms)
        rows.append({"batch": n, "per_s": round(rate, 1), "worst_ms": worst, "keeps_up": rate >= arrivals_per_s, "in_budget": worst <= LATENCY_BUDGET_MS})
    return rows


class Line:
    def __init__(self) -> None:
        self.queue: list[dict] = []
        self.dead: list[dict] = []
        self.review: dict[str, dict] = {}
        self.posted: dict[str, str] = {}
        self.seen: set[str] = set()
        self.done: list[dict] = []
        self.log: list[str] = []
        self.clock_ms = 0
        self.latencies: list[int] = []
        self.fails = 0
        self.breaker_open = False
        self.counts = {"received": 0, "duplicates": 0, "redelivered": 0, "second_writes_stopped": 0, "rejected_files": 0}

    def note(self, text: str) -> None:
        self.log = [f"t={self.clock_ms / 1000:.2f}s  {text}", *self.log][:60]

    def submit(self, source: str, text: str) -> dict:
        try:
            requests = PARSERS[source](text)
        except ValueError as e:
            self.counts["rejected_files"] += 1
            self.note(f"held whole {source} input, {e}")
            raise
        if len(self.seen) + len(requests) > CAPACITY:
            raise BadInput("session", f"holds at most {CAPACITY} requests: press Start over")
        added = dup = 0
        for req in requests:
            self.counts["received"] += 1
            if req.key in self.seen:
                dup += 1
                continue
            self.seen.add(req.key)
            self.queue.append({"req": req, "attempts": 0})
            added += 1
        self.counts["duplicates"] += dup
        self.note(f"{source}: queued {added}, skipped {dup} already seen")
        return {"queued": added, "duplicates": dup}

    def run(self, faults: dict | None = None, batch: int = 4) -> dict:
        faults = faults or {}
        batch = min(max(batch, 1), 32)
        self.queue.sort(key=lambda m: not m["req"].urgent)
        crashed = False
        while self.queue:
            items, self.queue = self.queue[:batch], self.queue[batch:]
            if self.breaker_open and not (faults.get("model_down") or faults.get("model_slow")):
                self.breaker_open, self.fails = False, 0
                self.note("breaker closed: the test call to the model answered")
            if self.breaker_open:
                for m in items:
                    self.to_review(m["req"], None, ["model is switched off by the breaker: a person decides"])
                continue
            slow, down = faults.get("model_slow"), faults.get("model_down")
            ms = LATENCY_BUDGET_MS if down else min(batch_ms(len(items), slow), LATENCY_BUDGET_MS)
            failed = down or batch_ms(len(items), slow) > LATENCY_BUDGET_MS
            self.clock_ms += ms
            self.latencies = [*self.latencies, ms][-200:]
            if failed:
                self.retry(items, "the model call failed" if down else "the model did not answer in time")
                continue
            self.fails = 0
            for m in items:
                req = m["req"]
                value, why = score(req)
                if value < APPROVE_AT or req.confidence < 0.8:
                    self.to_review(req, value, why)
                    continue
                self.post(req, "approved", "model", value)
                if faults.get("crash_after_write") and not crashed:
                    crashed = True
                    self.counts["redelivered"] += 1
                    self.note(f"worker stopped after writing {req.ref}, before confirming: delivered again")
                    self.post(req, "approved", "model", value)
        return {"queue": len(self.queue)}

    def retry(self, items: list[dict], reason: str) -> None:
        self.fails += 1
        self.note(f"{reason} (batch of {len(items)})")
        if self.fails >= BREAKER_AFTER and not self.breaker_open:
            self.breaker_open = True
            self.note("breaker open: stop calling the model, send work to people")
        again = []
        for m in items:
            m["attempts"] += 1
            if m["attempts"] >= MAX_ATTEMPTS:
                self.dead.append(m)
                self.note(f"{m['req'].ref} moved to dead letters after {MAX_ATTEMPTS} tries")
            else:
                again.append(m)
        if again:
            self.clock_ms += 500 * 2 ** (again[0]["attempts"] - 1)
        self.queue = again + self.queue

    def to_review(self, req: Request, value: float | None, why: list[str]) -> None:
        self.review[req.key] = req.dict() | {"score": value, "why": why}
        self.note(f"{req.ref} to nurse review")

    def post(self, req: Request, outcome: str, by: str, value: float | None) -> bool:
        if req.key in self.posted and not self.posted:
            self.counts["second_writes_stopped"] += 1
            self.note(f"{req.ref} is already in the old system: not written twice")
            return False
        self.posted[req.key] = outcome
        self.done.append({"ref": req.ref, "member": req.member, "cpt": req.cpt, "source": req.source, "outcome": outcome, "by": by, "score": value})
        self.note(f"{req.ref} written to the old system: {outcome} by {by}")
        return True

    def decide(self, key: str, decision: str) -> None:
        item = self.review.pop(key)
        req = Request(**{k: item[k] for k in ("source", "ref", "member", "cpt", "icd10", "urgent", "note", "confidence")})
        self.post(req, "approved" if decision == "approve" else "pended for more information", "nurse", item["score"])

    def replay(self) -> int:
        items, self.dead = self.dead, []
        for m in items:
            m["attempts"] = 0
        self.queue += items
        self.note(f"replayed {len(items)} dead letters")
        return len(items)

    def alerts(self) -> list[str]:
        out = []
        if self.breaker_open:
            out.append("The model is switched off by the breaker.")
        if self.dead:
            out.append(f"{len(self.dead)} requests are in dead letters.")
        fax = [r for r in self.review.values() if r["source"] == "fax" and r["confidence"] < 0.8]
        if len(fax) >= 2:
            out.append(f"Reading confidence fell on {len(fax)} faxes: check whether a form layout changed.")
        return out

    def p95(self) -> int:
        if not self.latencies:
            return 0
        s = sorted(self.latencies)
        return s[math.ceil(0.95 * len(s)) - 1]

    def state(self) -> dict:
        return {
            "queue": [m["req"].dict() | {"attempts": m["attempts"]} for m in self.queue],
            "dead": [m["req"].dict() | {"attempts": m["attempts"]} for m in self.dead],
            "review": list(self.review.values()),
            "done": self.done[-60:],
            "log": self.log,
            "alerts": self.alerts(),
            "stats": self.counts | {"written": len(self.posted), "p95_ms": self.p95(), "budget_ms": LATENCY_BUDGET_MS, "breaker": "open" if self.breaker_open else "closed"},
        }

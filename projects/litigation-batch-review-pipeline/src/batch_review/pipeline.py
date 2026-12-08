"""Resumable batch review. Every document gets an idempotency key (id + content hash + prompt version);
a committed result is never recomputed, so a crashed run resumes where it stopped and a repeat run costs nothing."""

from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass, field
from typing import Any

from . import guardrails, providers
from .corpus import PRIORITY, Doc

PROMPT_VERSION = "v1"
CHUNK_CHARS = 600
ATTEMPTS = 2
ACCEPT_CONF = 0.6


def sha(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def chunks(doc: Doc) -> list[str]:
    head = f"From: {doc.sender}\nTo: {doc.recipient}\nSubject: {doc.subject}\n\n"
    out, cur = [], ""
    for para in doc.body.split("\n\n"):
        if cur and len(cur) + len(para) > CHUNK_CHARS:
            out.append(cur)
            cur = ""
        cur = f"{cur}\n\n{para}" if cur else para
    out.append(cur)
    return [head + c for c in out]


@dataclass
class Stats:
    provider_calls: int = 0
    cache_hits: int = 0
    retries: int = 0
    failovers: int = 0
    rejected: int = 0
    cost: float = 0.0
    latencies: list[float] = field(default_factory=list)


class Cache:
    def __init__(self) -> None:
        self.data: dict[str, dict[str, Any]] = {}


@dataclass
class Job:
    id: str
    store: dict[str, dict[str, Any]] = field(default_factory=dict)
    dead: dict[str, dict[str, Any]] = field(default_factory=dict)
    stats: Stats = field(default_factory=Stats)
    state: str = "new"
    runs: int = 0


def _chain(mode: str) -> list[tuple[str, int]]:
    first = ("live", 2) if mode == "live" else ("model-a", ATTEMPTS)
    return [first, ("model-b", ATTEMPTS), ("rules", 1)]


def _call(provider: str, text: str, chaos: str, attempt: int, visitor: str) -> tuple[str, str]:
    if provider == "live":
        return providers.live(text, visitor)
    if provider == "rules":
        return providers.rules(text), "keyword rules"
    return providers.simulated(provider, text, chaos, attempt), "simulated " + provider


def _classify_chunk(text: str, job: Job, cache: Cache, chaos: str, mode: str, guard: bool,
                    visitor: str, events: list[str]) -> dict[str, Any]:
    key = sha(PROMPT_VERSION, mode, text)
    if guard and key in cache.data:
        job.stats.cache_hits += 1
        events.append("cache hit")
        return {**cache.data[key], "cached": True, "latency": 0.0}
    chain = _chain(mode) if guard else _chain(mode)[:1]
    spent = 0.0
    for idx, (prov, tries) in enumerate(chain):
        if idx:
            job.stats.failovers += 1
            events.append(f"failover to {prov}")
        for attempt in range(tries):
            if attempt:
                job.stats.retries += 1
            job.stats.provider_calls += 1
            t0 = time.perf_counter()
            try:
                raw, label = _call(prov, text, chaos, attempt, visitor)
            except providers.ProviderTimeout:
                spent += _ms(prov, t0)
                events.append(f"{prov}: timeout")
                continue
            spent += _ms(prov, t0)
            job.stats.cost += PRICE_OF(prov) * (len(text) / 4)
            v = guardrails.validate(raw, text) if guard else guardrails.lenient(raw)
            if not v.ok:
                job.stats.rejected += 1
                events.append(f"{prov}: rejected ({v.reason})")
                continue
            res = {"label": v.label, "quote": v.quote, "confidence": v.confidence,
                   "provider": prov, "source": label}
            if guard and prov != "rules" and v.label != "not_responsive":
                res = _second_opinion(res, text, job, chaos, events)
            if guard:
                cache.data[key] = res
            return {**res, "cached": False, "latency": spent}
    return {"label": None, "reason": "all_providers_failed", "latency": spent}




def _second_opinion(res: dict[str, Any], text: str, job: Job, chaos: str, events: list[str]) -> dict[str, Any]:
    """A confidently wrong label passes schema and quote checks. Every positive label is therefore
    confirmed by the cheaper provider; a disagreement keeps the more serious label and goes to a human."""
    job.stats.provider_calls += 1
    job.stats.cost += PRICE_OF("model-b") * (len(text) / 4)
    try:
        raw = providers.simulated("model-b", text, chaos, 0)
    except providers.ProviderTimeout:
        events.append("second opinion unavailable")
        return res
    v = guardrails.validate(raw, text)
    if v.ok and v.label == res["label"]:
        events.append(f"second opinion agrees ({v.label})")
        return res
    other = v.label if v.ok else res["label"]
    keep = max(res["label"], other, key=lambda x: PRIORITY[x])
    events.append(f"second opinion (model-b) says {v.label or v.reason}, first said {res['label']}: kept {keep}, flagged for review")
    return {**res, "label": keep, "confidence": 0.5}


def _ms(prov: str, t0: float) -> float:
    if prov == "live":
        return (time.perf_counter() - t0) * 1000
    return float(providers.LATENCY_MS.get(prov, 1500))


def PRICE_OF(prov: str) -> float:
    return providers.PRICE.get(prov, 0.0)


def review(doc: Doc, job: Job, cache: Cache, chaos: str, mode: str, guard: bool,
           visitor: str = "") -> dict[str, Any]:
    events: list[str] = []
    if not doc.body.strip():
        return {"doc_id": doc.id, "dead": True, "reason": "no_extractable_text", "events": ["no text layer: not retried"]}
    parts = chunks(doc)
    if len(parts) > 1:
        events.append(f"split into {len(parts)} chunks (context budget {CHUNK_CHARS} chars)")
    results = [_classify_chunk(t, job, cache, chaos, mode, guard, visitor, events) for t in parts]
    if any(r["label"] is None for r in results):
        return {"doc_id": doc.id, "dead": True, "reason": "all_providers_failed", "events": events}
    best = max(results, key=lambda r: (PRIORITY[r["label"]], r["confidence"]))
    weak = best["provider"] == "rules" or best["confidence"] < ACCEPT_CONF
    return {
        "doc_id": doc.id, "dead": False, "label": best["label"], "quote": best["quote"],
        "confidence": best["confidence"], "provider": best["provider"], "source": best["source"],
        "status": "needs_review" if weak else "accepted",
        "cached": all(r["cached"] for r in results), "latency": sum(r["latency"] for r in results),
        "events": events,
    }


def run(job: Job, docs: list[Doc], cache: Cache, chaos: str = "calm", mode: str = "sim",
        stop_after: int | None = None, guard: bool = True, visitor: str = "",
        only: set[str] | None = None) -> dict[str, Any]:
    job.runs += 1
    done_now = skipped = 0
    for doc in docs:
        if only is not None and doc.id not in only:
            continue
        key = sha(doc.id, doc.text, PROMPT_VERSION)
        if key in job.store:
            skipped += 1
            continue
        if doc.id in job.dead and only is None:
            continue
        if stop_after is not None and done_now >= stop_after:
            job.state = "interrupted"
            return summary(job, docs, skipped, done_now)
        out = review(doc, job, cache, chaos, mode, guard, visitor)
        done_now += 1
        if out["dead"]:
            job.dead[doc.id] = out
            continue
        job.dead.pop(doc.id, None)
        job.store[key] = out
        job.stats.latencies.append(out["latency"])
    job.state = "complete" if len(job.store) + len(job.dead) >= len(docs) else "partial"
    return summary(job, docs, skipped, done_now)


def _pct(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    return s[min(len(s) - 1, math.ceil(q * len(s)) - 1)]


def summary(job: Job, docs: list[Doc], skipped: int, processed: int) -> dict[str, Any]:
    st = job.stats
    res = list(job.store.values())
    return {
        "job": job.id, "state": job.state, "total": len(docs), "committed": len(res),
        "dead": len(job.dead), "needs_review": sum(r["status"] == "needs_review" for r in res),
        "processed_this_run": processed, "skipped_as_done": skipped, "runs": job.runs,
        "provider_calls": st.provider_calls, "cache_hits": st.cache_hits, "retries": st.retries,
        "failovers": st.failovers, "rejected_outputs": st.rejected, "cost_units": round(st.cost, 1),
        "latency_ms_p50": round(_pct(st.latencies, 0.5)), "latency_ms_p95": round(_pct(st.latencies, 0.95)),
    }


def results(job: Job, docs: list[Doc]) -> list[dict[str, Any]]:
    by_id = {r["doc_id"]: r for r in job.store.values()}
    out = []
    for d in docs:
        r = by_id.get(d.id) or job.dead.get(d.id)
        out.append({"doc_id": d.id, "subject": d.subject, **(r or {"status": "pending"}),
                    **({"status": "dead_letter"} if d.id in job.dead else {})})
    return out

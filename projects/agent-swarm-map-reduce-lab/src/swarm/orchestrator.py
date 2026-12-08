"""Fan out, merge, verify, stop. One Strategy is one answer to: how is the work split, how many agents, which model, when to stop."""

from __future__ import annotations

import asyncio
import heapq
import math
from collections import defaultdict
from dataclasses import asdict, dataclass

from . import agents
from .policy import CLASSES, Rec, Violation

CONCURRENCY = 64


@dataclass(frozen=True)
class Strategy:
    key: str
    title: str
    shard_by: str
    shard_size: int
    tier: str
    waves: int
    accept_votes: int
    verifier: bool = False
    early_stop: bool = False
    min_gain_pct: float = 0.08


STRATEGIES = {
    s.key: s
    for s in [
        Strategy("single", "One large agent per ledger slice", "chunk", 50, "large", 1, 1),
        Strategy("naive", "Swarm of small agents, any flag counts", "chunk", 50, "small", 3, 1),
        Strategy("sharded_vote", "Shard by employee, 3 small agents vote (2 of 3)", "entity", 70, "small", 3, 2),
        Strategy("routed", "Shard by employee, small agents, early stop, large verifier", "entity", 70, "small", 8, 1, True, True),
    ]
}


def shards(recs: list[Rec], by: str, size: int) -> list[list[Rec]]:
    if by == "chunk":
        return [recs[i : i + size] for i in range(0, len(recs), size)]
    groups: dict[str, list[Rec]] = defaultdict(list)
    for r in recs:
        groups[r.emp].append(r)
    out: list[list[Rec]] = []
    cur: list[Rec] = []
    for emp in sorted(groups):
        rows = groups[emp]
        if len(rows) > size:
            if cur:
                out.append(cur)
                cur = []
            out.extend(rows[i : i + size] for i in range(0, len(rows), size))
        elif len(cur) + len(rows) > size:
            out.append(cur)
            cur = list(rows)
        else:
            cur.extend(rows)
    if cur:
        out.append(cur)
    return out


async def fan_out(seed: int, wave: int, tier: str, parts: list[list[Rec]], truth: dict[str, Violation]) -> list[agents.AgentResult]:
    sem = asyncio.Semaphore(CONCURRENCY)

    async def one(i: int, shard: list[Rec]) -> agents.AgentResult:
        async with sem:
            await asyncio.sleep(0)
            return agents.run_agent(seed, f"w{wave}-s{i}", tier, shard, truth)

    return list(await asyncio.gather(*(one(i, s) for i, s in enumerate(parts))))


def makespan(durations: list[float], workers: int = CONCURRENCY) -> float:
    free = [0.0] * min(workers, max(1, len(durations)))
    heapq.heapify(free)
    for d in sorted(durations, reverse=True):
        heapq.heappush(free, heapq.heappop(free) + d)
    return max(free)


def score(accepted: set[str], truth: dict[str, Violation]) -> dict:
    tp = len(accepted & truth.keys())
    fp = len(accepted) - tp
    fn = len(truth) - tp
    p = tp / (tp + fp) if accepted else 0.0
    r = tp / len(truth) if truth else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}


async def run_async(strategy: Strategy, recs: list[Rec], truth: dict[str, Violation], seed: int) -> dict:
    parts = shards(recs, strategy.shard_by, strategy.shard_size)
    votes: dict[str, int] = defaultdict(int)
    guess: dict[str, str] = {}
    usd: list[float] = []
    n_agents = 0
    durations: list[float] = []
    wave_rows: list[dict] = []
    prev_consensus = 0
    stopped_early = False
    for wave in range(1, strategy.waves + 1):
        results = await fan_out(seed, wave, strategy.tier, parts, truth)
        n_agents += len(results)
        durations += [r.seconds for r in results]
        usd += [r.usd for r in results]
        for res in results:
            for rid, cls in res.flagged:
                votes[rid] += 1
                guess.setdefault(rid, cls)
        consensus = sum(1 for v in votes.values() if v >= 2)
        wave_rows.append({"wave": wave, "agents": n_agents, "candidates": len(votes), "consensus": consensus,
                          "consensus_true": sum(1 for k, v in votes.items() if v >= 2 and k in truth),
                          "true_found": sum(1 for k in votes if k in truth), "usd": round(math.fsum(usd), 4)})
        if strategy.early_stop and wave >= 3 and consensus - prev_consensus < strategy.min_gain_pct * max(consensus, 1):
            stopped_early = True
            break
        prev_consensus = consensus
    verify_calls = 0
    if strategy.verifier:
        accepted = set()
        for rid in votes:
            verify_calls += 1
            if agents.verify(seed, rid, truth):
                accepted.add(rid)
        usd.append(verify_calls * agents.VERIFY_TOKENS / 1000 * agents.TIERS["large"].usd_per_1k_tokens)
        durations.append(agents.TIERS["large"].seconds * 2)
    else:
        accepted = {rid for rid, v in votes.items() if v >= strategy.accept_votes}
    total = math.fsum(usd)
    sc = score(accepted, truth)
    by_class = {c: {"truth": sum(1 for v in truth.values() if v.cls == c),
                    "found": sum(1 for rid in accepted if rid in truth and truth[rid].cls == c)} for c in CLASSES}
    return {
        "strategy": asdict(strategy), "shards": len(parts), "agents": n_agents, "waves_run": len(wave_rows),
        "stopped_early": stopped_early, "verify_calls": verify_calls, "usd": round(total, 3),
        "usd_per_true": round(total / sc["tp"], 4) if sc["tp"] else None,
        "seconds": round(makespan(durations), 1), **sc, "by_class": by_class, "wave_rows": wave_rows,
        "accepted": sorted(accepted), "votes": {rid: votes[rid] for rid in sorted(votes)},
        "missed": sorted(set(truth) - accepted), "guess": guess,
    }


def run(strategy: Strategy, recs: list[Rec], truth: dict[str, Violation], seed: int) -> dict:
    return asyncio.run(run_async(strategy, recs, truth, seed))

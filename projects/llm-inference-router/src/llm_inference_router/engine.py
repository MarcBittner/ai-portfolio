"""Request lifecycle: policy -> cache -> rank -> try providers in order -> record a replayable decision."""

from __future__ import annotations

import hashlib
import threading
import time

from . import benchmark, gateway, policy, router
from .providers import BASELINE, BY_ID, CATALOGUE, EXPECTED_OUT, PREFIX_DISCOUNT, cost_usd, latency_ms

BREAKER_AFTER = 2


class Engine:
    def __init__(self, live: bool = True) -> None:
        self.lock = threading.RLock()
        self.live = live
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.bench = benchmark.run(0)
            self.failing: set[str] = set()
            self.fail_streak: dict[str, int] = {}
            self.cache: dict[str, dict] = {}
            self.prefixes: set[tuple[str, str]] = set()
            self.log: list[dict] = []

    def set_failing(self, provider: str, failing: bool) -> None:
        if provider not in BY_ID:
            raise KeyError(provider)
        with self.lock:
            if failing:
                self.failing.add(provider)
            else:
                self.failing.discard(provider)
                self.fail_streak.pop(provider, None)

    def run_benchmark(self, seed: int) -> dict:
        with self.lock:
            self.bench = benchmark.run(seed)
            return self.bench

    def _excluded(self) -> dict:
        return {
            p: f"circuit open after {n} consecutive failures" for p, n in self.fail_streak.items() if n >= BREAKER_AFTER
        }

    def preview(self, prompt: str, objective: str = "balanced") -> dict:
        task = router.classify_task(prompt)
        tokens_in = router.estimate_tokens(prompt)
        with self.lock:
            ranking = router.rank(task, tokens_in, self.bench["quality"], objective, self._excluded())
        return {"task": task, "tokens_in": tokens_in, "objective": objective, "ranking": [c.as_dict() for c in ranking]}

    def handle(
        self, prompt: str, system: str = "", objective: str = "balanced", live: bool | None = None, visitor: str = ""
    ) -> dict:
        if objective not in router.OBJECTIVES:
            raise ValueError(f"unknown objective {objective}")
        t0 = time.perf_counter()
        with self.lock:
            did = len(self.log) + 1
            task = router.classify_task(prompt)
            tokens_in = router.estimate_tokens(system + prompt)
            verdict = policy.check(system + "\n" + prompt)
            base = {
                "id": did,
                "ts": time.strftime("%H:%M:%S"),
                "task": task,
                "objective": objective,
                "prompt": prompt[:240],
                "tokens_in": tokens_in,
            }
            if not verdict.allowed:
                rec = {
                    **base,
                    "outcome": "blocked",
                    "policy": {"rule": verdict.rule, "reason": verdict.reason},
                    "provider": None,
                    "attempts": [],
                    "cost_usd": 0.0,
                    "baseline_cost_usd": 0.0,
                    "latency_ms": 0,
                    "cached": False,
                    "cached_in": 0,
                    "ranking": [],
                    "snapshot": None,
                }
                self.log.append(rec)
                return rec
            key = hashlib.sha256(f"{objective}|{system}|{prompt}".encode()).hexdigest()
            tokens_out = EXPECTED_OUT[task]
            base_cost = cost_usd(BY_ID[BASELINE], tokens_in, tokens_out)
            if key in self.cache:
                hit = self.cache[key]
                rec = {
                    **base,
                    "outcome": "cache_hit",
                    "policy": None,
                    "provider": hit["provider"],
                    "attempts": [],
                    "cost_usd": 0.0,
                    "baseline_cost_usd": base_cost,
                    "latency_ms": 5,
                    "cached": True,
                    "cached_in": tokens_in,
                    "ranking": [],
                    "snapshot": None,
                    "answer": hit["answer"],
                }
                self.log.append(rec)
                return rec
            excluded = self._excluded()
            snapshot = {"quality": self.bench["quality"], "excluded": excluded, "failing": sorted(self.failing)}
            ranking = router.rank(task, tokens_in, self.bench["quality"], objective, excluded)
            attempts, final = [], None
            for c in (c for c in ranking if c.eligible):
                if c.provider in self.failing:
                    self.fail_streak[c.provider] = self.fail_streak.get(c.provider, 0) + 1
                    attempts.append({"provider": c.provider, "ok": False, "error": "injected provider failure"})
                    continue
                self.fail_streak.pop(c.provider, None)
                attempts.append({"provider": c.provider, "ok": True})
                final = c
                break
            if final is None:
                rec = {
                    **base,
                    "outcome": "failed",
                    "policy": None,
                    "provider": None,
                    "attempts": attempts,
                    "cost_usd": 0.0,
                    "baseline_cost_usd": base_cost,
                    "latency_ms": 0,
                    "cached": False,
                    "cached_in": 0,
                    "ranking": [c.as_dict() for c in ranking],
                    "snapshot": snapshot,
                }
                self.log.append(rec)
                return rec
            p = BY_ID[final.provider]
            prefix_key = (p.id, hashlib.sha256(system.encode()).hexdigest())
            cached_in = 0
            if system and prefix_key in self.prefixes:
                cached_in = router.estimate_tokens(system)
            self.prefixes.add(prefix_key)
            cost = cost_usd(p, tokens_in, tokens_out, cached_in)
            sim_ms = latency_ms(p, tokens_out) + 40 * sum(1 for a in attempts if not a["ok"])
            rec = {
                **base,
                "outcome": "routed",
                "policy": None,
                "provider": p.id,
                "attempts": attempts,
                "cost_usd": cost,
                "baseline_cost_usd": base_cost,
                "latency_ms": sim_ms,
                "cached": False,
                "cached_in": cached_in,
                "ranking": [c.as_dict() for c in ranking],
                "snapshot": snapshot,
                "fell_back": len(attempts) > 1,
            }
            self.log.append(rec)
        use_live = self.live if live is None else live
        ans = gateway.complete(prompt, visitor) if use_live else {"text": "", "tier": "off", "label": "live text off"}
        ans["wall_ms"] = round((time.perf_counter() - t0) * 1000)
        with self.lock:
            rec["answer"] = ans
            self.cache[key] = {"provider": p.id, "answer": ans}
        return rec

    def replay(self, decision_id: int) -> dict:
        with self.lock:
            rec = next((r for r in self.log if r["id"] == decision_id), None)
        if rec is None:
            raise KeyError(decision_id)
        if rec["outcome"] in ("blocked", "cache_hit"):
            v = policy.check(rec["prompt"]) if rec["outcome"] == "blocked" else None
            return {
                "id": decision_id,
                "reproduced": rec["outcome"] == "cache_hit" or (v is not None and not v.allowed),
                "detail": "policy verdict recomputed" if v else "served from cache; nothing to re-rank",
            }
        snap = rec["snapshot"]
        ranking = router.rank(rec["task"], rec["tokens_in"], snap["quality"], rec["objective"], snap["excluded"])
        first_ok = next((a["provider"] for a in rec["attempts"] if a["ok"]), None)
        replayed = [c.provider for c in ranking if c.eligible and c.provider not in snap["failing"]]
        got = replayed[0] if replayed else None
        return {
            "id": decision_id,
            "reproduced": got == first_ok and [c.as_dict() for c in ranking] == rec["ranking"],
            "logged_choice": first_ok,
            "replayed_choice": got,
        }

    def stats(self) -> dict:
        with self.lock:
            log = list(self.log)
        routed = [r for r in log if r["outcome"] == "routed"]
        hits = [r for r in log if r["outcome"] == "cache_hit"]
        actual = sum(r["cost_usd"] for r in log)
        baseline = sum(r["baseline_cost_usd"] for r in log if r["outcome"] in ("routed", "cache_hit"))
        by_provider: dict = {}
        for r in routed:
            d = by_provider.setdefault(r["provider"], {"requests": 0, "cost_usd": 0.0})
            d["requests"] += 1
            d["cost_usd"] += r["cost_usd"]
        tin = sum(r["tokens_in"] for r in routed)
        cin = sum(r["cached_in"] for r in routed)
        prefix_saved = sum(r["cached_in"] * PREFIX_DISCOUNT * BY_ID[r["provider"]].price_in / 1_000_000 for r in routed)
        return {
            "requests": len(log),
            "routed": len(routed),
            "cache_hits": len(hits),
            "blocked": sum(r["outcome"] == "blocked" for r in log),
            "fallbacks": sum(1 for r in routed if r.get("fell_back")),
            "failed": sum(r["outcome"] == "failed" for r in log),
            "actual_cost_usd": actual,
            "baseline_cost_usd": baseline,
            "saved_usd": baseline - actual,
            "saved_pct": (baseline - actual) / baseline * 100 if baseline else 0.0,
            "response_cache_saved_usd": sum(r["baseline_cost_usd"] for r in hits),
            "prefix_cache_saved_usd": prefix_saved,
            "tokens_in": tin,
            "prefix_cached_tokens": cin,
            "prefix_cached_pct": cin / tin * 100 if tin else 0.0,
            "mean_latency_ms": sum(r["latency_ms"] for r in routed) / len(routed) if routed else 0.0,
            "by_provider": by_provider,
            "providers": [
                {"id": p.id, "failing": p.id in self.failing, "breaker_open": p.id in self._excluded()}
                for p in CATALOGUE
            ],
        }

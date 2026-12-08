"""Offline eval: the seeded cluster against its answer key, plus generated clusters with
injected faults and near-miss negatives. Run: python -m storage_advisor.evaluate"""

from __future__ import annotations

import json
import random
import sys
from typing import Any

from . import advise, data, sim

KINDS = ["promote_starved", "repack_small_files", "demote_cold", "retention", "expand_capacity"]
SEED_KEY = {
    ("promote_starved", "web-text-v3"), ("repack_small_files", "img-crops-224"),
    ("retention", "pretrain-llm-a"), ("demote_cold", "eval-archive-2025"),
    ("expand_capacity", "vast"),
}
GATE = {"precision": 0.95, "recall": 0.95, "converged": 0.9}


def _healthy(rng: random.Random) -> dict[str, Any]:
    env = data.seed_env()
    env["datasets"], env["jobs"], env["checkpoints"] = [], [], []
    n = rng.randint(2, 4)
    for i in range(n):
        env["datasets"].append({"id": f"corpus-{i}", "placement": {"vast": round(rng.uniform(8, 40), 1)},
                                "avg_file_kb": rng.choice([65_536, 262_144, 1_048_576]),
                                "last_access_days": rng.randint(0, 20)})
        env["jobs"].append({"id": f"job-{i}", "gpus": rng.choice([16, 32, 64]),
                            "dataset": f"corpus-{i}", "demand_gbps": round(rng.uniform(1, 8), 1)})
    env["datasets"].append({"id": "archive-x", "placement": {"ceph": round(rng.uniform(20, 100), 1)},
                            "avg_file_kb": 262_144, "last_access_days": rng.randint(0, 200)})
    env["checkpoints"].append({"id": "run-ok", "size_tb": round(rng.uniform(0.05, 0.4), 2),
                               "interval_min": 60, "run_hours": rng.choice([24, 48, 72]), "tier": "ceph",
                               "policy": {"keep_last": 3, "keep_every": rng.choice([5, 6]), "keep_final": True}})
    slope_ = round(rng.uniform(0.5, 1.5), 2)
    env["history"] = {"vast": sim_hist(sim.used_tb(env, "vast"), slope_)}
    return env


def sim_hist(used: float, daily: float) -> list[float]:
    return [round(used - daily * (29 - i), 4) for i in range(30)]


def _inject(env: dict[str, Any], rng: random.Random, kind: str, positive: bool) -> tuple[str, str] | None:
    tag = kind[:4]
    if kind == "promote_starved":
        d = round(rng.uniform(16, 60), 1) if positive else round(rng.uniform(6, 13.0), 1)
        tb = round(rng.uniform(10, 45), 1)
        env["datasets"].append({"id": f"{tag}-set", "placement": {"ceph": tb}, "avg_file_kb": 262_144,
                                "last_access_days": 0})
        env["jobs"].append({"id": f"{tag}-job", "gpus": rng.choice([64, 256, 512]),
                            "dataset": f"{tag}-set", "demand_gbps": d})
        return (kind, f"{tag}-set") if positive else None
    if kind == "repack_small_files":
        kb = rng.choice([16, 32, 48, 64, 96])
        cap = 0.25 * kb
        d = round(cap * (rng.uniform(1.3, 2.0) if positive else rng.uniform(0.5, 1.05)), 2)
        env["datasets"].append({"id": f"{tag}-set", "placement": {"vast": round(rng.uniform(5, 40), 1)},
                                "avg_file_kb": kb, "last_access_days": 0})
        env["jobs"].append({"id": f"{tag}-job", "gpus": rng.choice([16, 64]), "dataset": f"{tag}-set",
                            "demand_gbps": d})
        return (kind, f"{tag}-set") if positive else None
    if kind == "demote_cold":
        idle = rng.randint(120, 400) if positive else rng.randint(20, 80)
        env["datasets"].append({"id": f"{tag}-set", "placement": {"vast": round(rng.uniform(5, 40), 1)},
                                "avg_file_kb": 4096, "last_access_days": idle})
        if not positive and rng.random() < 0.5:
            env["datasets"][-1]["last_access_days"] = rng.randint(120, 400)
            env["jobs"].append({"id": f"{tag}-job", "gpus": 0, "dataset": f"{tag}-set", "demand_gbps": 0.1})
        return (kind, f"{tag}-set") if positive else None
    if kind == "retention":
        if positive:
            c = {"id": f"{tag}-run", "size_tb": round(rng.uniform(0.5, 1.2), 2),
                 "interval_min": rng.choice([30, 60]), "run_hours": rng.choice([60, 96, 120]),
                 "tier": "ceph", "policy": None}
        else:
            c = {"id": f"{tag}-run", "size_tb": round(rng.uniform(0.01, 0.08), 2), "interval_min": 60,
                 "run_hours": 96, "tier": "ceph", "policy": None}
        env["checkpoints"].append(c)
        return (kind, c["id"]) if positive else None
    if kind == "expand_capacity":
        s = round(rng.uniform(2.0, 4.0), 2)
        days = rng.uniform(8, 38) if positive else rng.uniform(48, 120)
        other = sim.used_tb(env, "vast")
        filler = round(0.95 * 420 - s * days - other, 2)
        if filler < 0:
            return None
        env["datasets"].append({"id": "capacity-filler", "placement": {"vast": filler}, "avg_file_kb": 1_048_576,
                                "last_access_days": 1})
        env["jobs"].append({"id": "filler-job", "gpus": 0, "dataset": "capacity-filler", "demand_gbps": 0.2})
        env["history"] = {"vast": sim_hist(sim.used_tb(env, "vast"), s)}
        return (kind, "vast") if positive else None
    raise ValueError(kind)


def generate(seed: int) -> tuple[dict[str, Any], set[tuple[str, str]]]:
    rng = random.Random(seed)
    env = _healthy(rng)
    key: set[tuple[str, str]] = set()
    for kind in KINDS:
        roll = rng.random()
        if roll < 0.4:
            hit = _inject(env, rng, kind, True)
            if hit:
                key.add(hit)
        elif roll < 0.8:
            _inject(env, rng, kind, False)
    return env, key


def run(n: int = 60) -> dict[str, Any]:
    cases = [("seeded", data.seed_env(), SEED_KEY)]
    cases += [(f"gen-{i}", *generate(i)) for i in range(n)]
    tp = dict.fromkeys(KINDS, 0)
    fp = dict.fromkeys(KINDS, 0)
    fn = dict.fromkeys(KINDS, 0)
    misses: list[dict[str, Any]] = []
    converged = 0
    for name, env, key in cases:
        got = {(f["kind"], f["target"]) for f in advise.findings(env)}
        for k in KINDS:
            exp_k = {x for x in key if x[0] == k}
            got_k = {x for x in got if x[0] == k}
            tp[k] += len(exp_k & got_k)
            fp[k] += len(got_k - exp_k)
            fn[k] += len(exp_k - got_k)
        if got != key:
            misses.append({"case": name, "missed": sorted(key - got), "extra": sorted(got - key)})
        end, _ = advise.converge(env)
        converged += not advise.findings(end)
    per = {}
    for k in KINDS:
        p = tp[k] / (tp[k] + fp[k]) if tp[k] + fp[k] else 1.0
        r = tp[k] / (tp[k] + fn[k]) if tp[k] + fn[k] else 1.0
        per[k] = {"tp": tp[k], "fp": fp[k], "fn": fn[k], "precision": round(p, 3), "recall": round(r, 3)}
    conv = round(converged / len(cases), 3)
    ok = all(v["precision"] >= GATE["precision"] and v["recall"] >= GATE["recall"] for v in per.values())
    ok = ok and conv >= GATE["converged"]
    return {"cases": len(cases), "per_class": per, "converged": conv, "gate": GATE, "passed": ok,
            "misses": misses[:10],
            "note": "Clusters are generated by code written alongside the detectors: a regression guard, not a benchmark."}


def main() -> int:
    r = run()
    print(json.dumps(r, indent=2))
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

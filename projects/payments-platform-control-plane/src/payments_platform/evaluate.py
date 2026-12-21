"""Offline eval: the seeded platform against its answer key, generated platforms with injected
faults and near-miss negatives, and labelled log snippets for the diagnoser.
Run: python -m payments_platform.evaluate"""

from __future__ import annotations

import json
import random
import sys
from typing import Any

from . import advise, data, diagnose

KINDS = ["eks_scale", "eks_upgrade", "crdb_zone", "kafka_scale", "temporal_workers", "redis_shards",
         "ci_pipeline", "ci_supply_chain", "iac_ownership"]
SEED_KEY = {
    ("eks_scale", "card-auth-api"), ("eks_upgrade", "cluster"), ("crdb_zone", "cockroachdb"),
    ("kafka_scale", "card-auth-events"), ("temporal_workers", "card-settlement"),
    ("redis_shards", "redis"), ("ci_pipeline", "release.yml"), ("ci_supply_chain", "release.yml"),
    ("iac_ownership", "risk-scoring"), ("iac_ownership", "settlement-worker"),
}
GATE = {"precision": 0.95, "recall": 0.95, "converged": 0.9, "diagnosis": 0.95}
GOOD_ADDONS = {"vpc-cni": "1.18.3", "coredns": "1.11.3", "ebs-csi": "1.30.0"}


def _healthy(rng: random.Random) -> dict[str, Any]:
    env = data.seed_env()
    env["eks"].update(version="1.29", support_days=rng.randint(120, 300),
                      hpa_max=rng.randint(60, 90), addons=dict(GOOD_ADDONS))
    env["eks"]["nodegroups"] = [
        {"id": "ng-api", "nodes": 12, "max_nodes": rng.randint(36, 48)},
        {"id": "ng-workers", "nodes": 8, "max_nodes": 16},
        {"id": "ng-system", "nodes": 3, "max_nodes": 3},
    ]
    env["cockroach"].update(
        nodes=rng.randint(6, 8), replicas=3,
        azs={"us-east-1a": rng.randint(2, 3), "us-east-1b": rng.randint(2, 3), "us-east-1c": rng.randint(1, 2)},
        lease_skew_pct=rng.randint(18, 35))
    env["kafka"].update(partitions=rng.randint(24, 36), replication_factor=3, min_insync_replicas=2,
                        lag_per_partition=[rng.randint(100, 4000) for _ in range(24)])
    env["temporal"].update(workers=rng.randint(6, 10), backlog=rng.randint(0, 1200),
                           backlog_rate_per_min=rng.randint(-200, 50), rate_limit_per_sec=2000)
    env["redis"].update(shards=rng.randint(3, 5), cluster_mode=True, conn_pct=rng.randint(15, 40), replicas=1)
    env["cicd"].update(runner_pool=4, cache=True, unit_shards=8, scan_parallel=True, smoke_e2e=True,
                       static_keys=[{"name": "K", "age_days": rng.randint(5, 80)}],
                       artifacts_30d=20, signed_30d=20, oidc=True, in_flight=False, dry_run_ok=True)
    env["goldenpath"]["ownership"] = {"payments": True, "ledger": True, "risk": True, "settlement": True}
    for s in env["goldenpath"]["services"]:
        mod = next(m for m in env["goldenpath"]["modules"] if m["name"] == s["module"])
        s["version"] = mod["latest"]
        s["engine"] = mod["engine"]
        s["tickets"] = 0
    return env


def _inject(env: dict[str, Any], rng: random.Random, kind: str, positive: bool) -> tuple[str, str] | None:
    if kind == "eks_scale":
        api = next(g for g in env["eks"]["nodegroups"] if g["id"] == "ng-api")
        if positive:
            if rng.random() < 0.5:
                env["eks"]["hpa_max"] = rng.randint(30, 58)
            else:
                api["max_nodes"] = rng.randint(18, 34)
            return kind, "card-auth-api"
        if rng.random() < 0.5:
            env["eks"]["hpa_max"], api["max_nodes"] = 60, 36
        return None
    if kind == "eks_upgrade":
        if positive:
            env["eks"]["support_days"] = rng.randint(5, 55)
            if rng.random() < 0.6:
                env["eks"]["addons"] = {"vpc-cni": "1.15.0", "coredns": "1.11.1", "ebs-csi": "1.28.0"}
            return kind, "cluster"
        env["eks"]["support_days"] = rng.randint(62, 90)
        if rng.random() < 0.5:
            env["eks"]["addons"] = {"vpc-cni": "1.15.0", "coredns": "1.11.1", "ebs-csi": "1.28.0"}
        return None
    if kind == "crdb_zone":
        if positive:
            if rng.random() < 0.5:
                env["cockroach"]["azs"] = {"us-east-1a": 3, "us-east-1b": 2, "us-east-1c": 0}
                env["cockroach"]["lease_skew_pct"] = rng.randint(25, 35)
            else:
                env["cockroach"]["azs"] = {"us-east-1a": 2, "us-east-1b": 2, "us-east-1c": 2}
                env["cockroach"]["lease_skew_pct"] = rng.randint(42, 55)
            return kind, "cockroachdb"
        env["cockroach"]["lease_skew_pct"] = rng.randint(36, 39)
        return None
    if kind == "kafka_scale":
        k = env["kafka"]
        if positive:
            p = rng.randint(4, 18)
            k["partitions"] = p
            lags = [rng.randint(200, 800) for _ in range(p - 1)] + [rng.randint(13000, 40000)]
            k["lag_per_partition"] = lags
            k["min_insync_replicas"] = 1 if rng.random() < 0.6 else 2
            return kind, "card-auth-events"
        p = rng.randint(24, 36)
        lags = [rng.randint(500, 3000) for _ in range(p)]
        lags[rng.randrange(p)] = rng.randint(9000, 11500)
        k.update(partitions=p, lag_per_partition=lags, min_insync_replicas=2)
        return None
    if kind == "temporal_workers":
        t = env["temporal"]
        if positive:
            t.update(workers=rng.randint(1, 4), backlog=rng.randint(6000, 30000))
            return kind, "card-settlement"
        t.update(workers=rng.randint(6, 9), backlog=rng.randint(800, 4500))
        return None
    if kind == "redis_shards":
        r = env["redis"]
        if positive:
            r.update(shards=rng.randint(1, 2), conn_pct=rng.randint(72, 95), cluster_mode=False)
            return kind, "redis"
        r.update(shards=rng.randint(3, 5), conn_pct=rng.randint(60, 69))
        return None
    if kind == "ci_pipeline":
        ci = env["cicd"]
        if positive:
            if rng.random() < 0.5:
                ci["cache"] = False
            else:
                ci["smoke_e2e"] = False
            if rng.random() < 0.4:
                ci["scan_parallel"] = False
            return kind, "release.yml"
        return None
    if kind == "ci_supply_chain":
        ci = env["cicd"]
        if positive:
            mode = rng.randrange(3)
            if mode == 0:
                ci["static_keys"] = [{"name": "K", "age_days": rng.randint(95, 500)}]
            elif mode == 1:
                ci["signed_30d"] = rng.randint(0, ci["artifacts_30d"] - 1)
            else:
                ci["oidc"] = False
            return kind, "release.yml"
        ci["static_keys"] = [{"name": "K", "age_days": rng.randint(85, 89)}]
        ci["signed_30d"] = ci["artifacts_30d"]
        ci["oidc"] = True
        return None
    if kind == "iac_ownership":
        if not positive:
            return None
        svcs = env["goldenpath"]["services"]
        svc = svcs[rng.randrange(len(svcs))]
        mod = next(m for m in env["goldenpath"]["modules"] if m["name"] == svc["module"])
        if rng.random() < 0.5:
            svc["version"] = "hand-rolled"
        else:
            svc["version"] = mod["latest"]
            env["goldenpath"]["ownership"][svc["team"]] = False
        svc["tickets"] = rng.randint(1, 8)
        return kind, svc["service"]
    return None


def generate(seed: int) -> tuple[dict[str, Any], set[tuple[str, str]]]:
    rng = random.Random(seed)
    env = _healthy(rng)
    key: set[tuple[str, str]] = set()
    for kind in KINDS:
        roll = rng.random()
        if roll < 0.45:
            hit = _inject(env, rng, kind, True)
            if hit:
                key.add(hit)
        elif roll < 0.85:
            _inject(env, rng, kind, False)
    return env, key


NOISE = ["alb INFO health check 200 OK", "card-auth-api INFO request id=4481 completed in 21ms",
         "kubelet INFO Successfully assigned card-auth-api to node ip-10-0-4-19",
         "release INFO dry run passed on test tag", "qps INFO 312 requests/s at the edge"]
SIGNS = {
    "redis_maxclients": ["card-auth-api ERROR redis: ERR max number of clients reached",
                         "card-auth-api WARN redis: pool timeout after 250ms"],
    "kafka_partition_skew": ["kafka-consumer WARN consumer group card-events lag 51200 on partition 0",
                             "kafka-consumer WARN partition 0 lag 48210"],
    "cockroach_hotspot": ["ledger-svc ERROR restart transaction: TransactionRetryWithProtoRefreshError",
                          "ledger-svc ERROR transaction deadline exceeded after 2s"],
    "temporal_starved": ["temporal-frontend WARN ScheduleToStart timeout on card-settlement workflow run 9d31",
                         "temporal-frontend WARN task queue card-settlement backlog 14200"],
    "eks_oom": ["kubelet WARN Container risk-worker terminated: OOMKilled", "kubelet WARN exit code: 137"],
    "irsa_denied": ["card-auth-api ERROR AccessDenied: not authorized to perform secretsmanager:GetSecretValue",
                    "card-auth-api ERROR WebIdentityErr: failed to retrieve credentials"],
}
NEAR_MISS = ["card-auth-api INFO redis: pool healthy, 412 connections open",
             "kafka-consumer INFO consumer group card-events rebalanced",
             "ledger-svc INFO transaction committed in 12ms",
             "temporal-frontend INFO task queue card-settlement pollers 6 healthy",
             "kubelet INFO memory usage 310Mi of 512Mi, no OOM events",
             "card-auth-api INFO assumed role arn:aws:sts::111122223333:assumed-role/card-auth-api"]


def diagnosis_cases(n: int = 100) -> list[tuple[str, str, str | None]]:
    rng = random.Random(11)
    out: list[tuple[str, str, str | None]] = []
    causes = list(SIGNS)
    for i in range(n):
        lines = [rng.choice(NOISE) for _ in range(rng.randint(2, 6))]
        if i % 7 == 6:
            lines += rng.sample(NEAR_MISS, 3)
            label = None
        else:
            label = causes[i % len(causes)]
            lines += rng.sample(SIGNS[label], rng.randint(1, 2))
        rng.shuffle(lines)
        out.append((f"diag-{i}", "\n".join(f"2026-12-18T10:00:{j:02d}Z {x}" for j, x in enumerate(lines)), label))
    return out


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
            e = {x for x in key if x[0] == k}
            g = {x for x in got if x[0] == k}
            tp[k] += len(e & g)
            fp[k] += len(g - e)
            fn[k] += len(e - g)
        if got != key:
            misses.append({"case": name, "missed": sorted(key - got), "extra": sorted(got - key)})
        end, _ = advise.converge(env)
        converged += not advise.findings(end)
    per = {}
    for k in KINDS:
        p = tp[k] / (tp[k] + fp[k]) if tp[k] + fp[k] else 1.0
        r = tp[k] / (tp[k] + fn[k]) if tp[k] + fn[k] else 1.0
        per[k] = {"tp": tp[k], "fp": fp[k], "fn": fn[k], "precision": round(p, 3), "recall": round(r, 3)}
    dcases = diagnosis_cases()
    right = 0
    wrong: list[dict[str, Any]] = []
    for name, logs, label in dcases:
        got_c = diagnose.diagnose(logs)["cause"]
        right += got_c == label
        if got_c != label:
            wrong.append({"case": name, "expected": label, "got": got_c})
    acc = round(right / len(dcases), 3)
    conv = round(converged / len(cases), 3)
    ok = all(v["precision"] >= GATE["precision"] and v["recall"] >= GATE["recall"] for v in per.values())
    ok = ok and conv >= GATE["converged"] and acc >= GATE["diagnosis"]
    return {"cases": len(cases), "per_class": per, "converged": conv,
            "diagnosis": {"cases": len(dcases), "correct": right, "accuracy": acc, "wrong": wrong[:5]},
            "gate": GATE, "passed": ok, "misses": misses[:10],
            "note": "Platforms and logs are generated by code written alongside the detectors: a regression guard, not a benchmark."}


def main() -> int:
    r = run()
    print(json.dumps(r, indent=2))
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

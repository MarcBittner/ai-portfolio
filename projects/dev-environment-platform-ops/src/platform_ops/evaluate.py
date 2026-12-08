"""Offline eval: the seeded platform against its answer key, generated platforms with injected
faults and near-miss negatives, and labelled log snippets for the diagnoser.
Run: python -m platform_ops.evaluate"""

from __future__ import annotations

import json
import random
import sys
from typing import Any

from . import advise, data, diagnose

KINDS = ["template_drift", "idle_workspaces", "provision_failures", "k8s_upgrade", "release_hardening"]
SEED_KEY = {("template_drift", "go-backend"), ("idle_workspaces", "data-science"),
            ("provision_failures", "data-science"), ("k8s_upgrade", "cluster"),
            ("release_hardening", "release.yml")}
GATE = {"precision": 0.95, "recall": 0.95, "converged": 0.9, "diagnosis": 0.95}
GOOD_ADDONS = {"vpc-cni": "1.18.3", "coredns": "1.11.3", "cluster-autoscaler": "1.31.0"}


def _healthy(rng: random.Random) -> dict[str, Any]:
    env = data.seed_env()
    env["templates"], env["workspaces"] = [], []
    env["cluster"].update(version="1.29", support_days=rng.randint(120, 300), addons=dict(GOOD_ADDONS))
    env["release"].update(static_keys=[{"name": "K", "age_days": rng.randint(5, 80)}],
                          artifacts_30d=10, signed_30d=10)
    for i in range(rng.randint(2, 3)):
        _template(env, rng, f"base{i}", autostop=8, attempts=200, fails={"user_quota": rng.randint(2, 12)})
    return env


def _template(env: dict[str, Any], rng: random.Random, id_: str, autostop: int | None, attempts: int,
              fails: dict[str, int], n: int = 6, idle: float = 3.0, usd: float = 0.2, stale: int = 0) -> None:
    env["templates"].append({"id": id_, "git_version": "v5", "autostop_h": autostop, "attempts": attempts,
                             "failures": fails})
    for i in range(n):
        env["workspaces"].append({"id": f"{id_}-{i}", "template": id_, "version": "v4" if i < stale else "v5",
                                  "idle_h_day": idle, "usd_hour": usd, "active": rng.random() < 0.15})


def _inject(env: dict[str, Any], rng: random.Random, kind: str, positive: bool) -> tuple[str, str] | None:
    tag = kind[:4]
    if kind == "template_drift":
        if not positive:
            return None
        _template(env, rng, f"{tag}-tpl", 8, 200, {}, n=rng.randint(6, 30), stale=0)
        n = len([w for w in env["workspaces"] if w["template"] == f"{tag}-tpl"])
        for w in env["workspaces"][-n:][: rng.randint(2, n)]:
            w["version"] = "v4"
        return kind, f"{tag}-tpl"
    if kind == "idle_workspaces":
        if positive:
            _template(env, rng, f"{tag}-tpl", None, 100, {}, n=rng.randint(4, 10),
                      idle=rng.uniform(10, 16), usd=rng.uniform(0.5, 1.0))
        elif rng.random() < 0.5:
            _template(env, rng, f"{tag}-tpl", None, 100, {}, n=rng.randint(2, 4), idle=5.0, usd=0.1)
        else:
            _template(env, rng, f"{tag}-tpl", 4, 100, {}, n=8, idle=14.0, usd=0.9)
        return (kind, f"{tag}-tpl") if positive else None
    if kind == "provision_failures":
        n = 200
        if positive:
            f = {"image_pull_rate_limit": rng.randint(30, 70), "user_quota": rng.randint(0, 5)}
        elif rng.random() < 0.5:
            f = {"image_pull_rate_limit": rng.randint(8, 18)}
        else:
            f = {"user_quota": rng.randint(40, 70), "image_pull_rate_limit": rng.randint(0, 10)}
        _template(env, rng, f"{tag}-tpl", 8, n, f)
        return (kind, f"{tag}-tpl") if positive else None
    if kind == "k8s_upgrade":
        if positive:
            env["cluster"]["support_days"] = rng.randint(5, 55)
            if rng.random() < 0.6:
                env["cluster"]["addons"]["vpc-cni"] = "1.15.0"
            if rng.random() < 0.4:
                env["cluster"]["addons"]["cluster-autoscaler"] = "1.29.2"
        else:
            env["cluster"]["support_days"] = rng.randint(62, 90)
        return (kind, "cluster") if positive else None
    if positive:
        env["release"]["static_keys"] = [{"name": "K", "age_days": rng.randint(95, 500)}]
        if rng.random() < 0.5:
            env["release"]["signed_30d"] = rng.randint(0, 9)
    elif rng.random() < 0.5:
        env["release"]["static_keys"] = [{"name": "K", "age_days": 89}]
    return (kind, "release.yml") if positive else None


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


NOISE = ["kubelet: Successfully assigned workspace to node", "coder-provisioner: refreshing state",
         "kubelet: Started container agent", "coder-provisioner: WARN retrying request (attempt 1)",
         "kubelet: Created container main"]
SIGNS = {
    "image_pull_rate_limit": ["kubelet: Failed to pull image: toomanyrequests: rate limit",
                              "kubelet: Back-off pulling image: 429 Too Many Requests"],
    "oom_killed": ["kubelet: Container main terminated: OOMKilled", "kubelet: exit code: 137"],
    "volume_quota": ["scheduler: pod has unbound immediate PersistentVolumeClaims",
                     "storage: exceeded quota: home-quota, requested: requests.storage=20Gi"],
    "iam_denied": ["agent: AccessDenied: not authorized to perform s3:GetObject",
                   "sts: AssumeRoleWithWebIdentity failed"],
    "network_timeout": ["agent: dial tcp 10.2.4.9:5432: i/o timeout", "agent: context deadline exceeded"],
}
NEAR_MISS = ["coder-provisioner: WARN retrying request (attempt 2)", "kubelet: Back-off restarting failed container",
             "kubelet: memory usage 310Mi of 512Mi, no OOM events", "agent: connection established"]


def diagnosis_cases(n: int = 100) -> list[tuple[str, str, str | None]]:
    rng = random.Random(11)
    out: list[tuple[str, str, str | None]] = []
    for i in range(n):
        lines = [rng.choice(NOISE) for _ in range(rng.randint(2, 6))]
        if i % 6 == 5:
            lines += rng.sample(NEAR_MISS, 3)
            label = None
        else:
            label = list(SIGNS)[i % 5]
            lines += rng.sample(SIGNS[label], rng.randint(1, 2))
        rng.shuffle(lines)
        out.append((f"diag-{i}", "\n".join(f"2026-12-01T10:00:{j:02d}Z {x}" for j, x in enumerate(lines)), label))
    return out


def run(n: int = 60) -> dict[str, Any]:
    cases = [("seeded", data.seed_env(), SEED_KEY)]
    cases += [(f"gen-{i}", *generate(i)) for i in range(n)]
    tp, fp, fn = (dict.fromkeys(KINDS, 0) for _ in range(3))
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

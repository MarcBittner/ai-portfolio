"""Spec validation, dry-run planning and commit, node-loss handling, and ranked fixes for a failed reconcile."""

from __future__ import annotations

import hashlib
import json
import math

from . import cluster as cl
from . import sizing

DEFAULTS = dict(replicas=1, tensorParallelSize="auto", gpuType=None, maxModelLen=8192, gpuMemoryUtilization=0.9, quantization="none",
                expectedConcurrency=8, avgContextTokens=2000)
FIELDS = ("name", "tenant", "model", *DEFAULTS)


def normalise(spec: dict) -> dict:
    out = {**DEFAULTS, **{k: v for k, v in spec.items() if k in FIELDS}}
    if out["tensorParallelSize"] in (None, 0, ""):
        out["tensorParallelSize"] = "auto"
    return out


def validate(spec: dict) -> list[str]:
    errs = []
    if spec.get("model") not in sizing.MODELS:
        errs.append(f"model must be one of {sorted(sizing.MODELS)}")
    if spec.get("tenant") not in cl.TENANT_QUOTA:
        errs.append(f"tenant must be one of {sorted(cl.TENANT_QUOTA)}")
    if not isinstance(spec.get("replicas"), int) or not 1 <= spec["replicas"] <= 16:
        errs.append("replicas must be an integer from 1 to 16")
    tp = spec.get("tensorParallelSize")
    if tp != "auto" and tp not in sizing.TP_CHOICES:
        errs.append("tensorParallelSize must be auto, 1, 2, 4 or 8")
    if spec.get("gpuType") not in (None, *sizing.GPUS):
        errs.append(f"gpuType must be unset or one of {sorted(sizing.GPUS)}")
    if spec.get("quantization") not in ("none", "fp8"):
        errs.append("quantization must be none or fp8")
    if not isinstance(spec.get("maxModelLen"), int) or spec["maxModelLen"] < 1024:
        errs.append("maxModelLen must be an integer of at least 1024")
    elif spec.get("model") in sizing.MODELS and spec["maxModelLen"] > sizing.MODELS[spec["model"]]["native_ctx"]:
        errs.append(f"maxModelLen exceeds the model's native context of {sizing.MODELS[spec['model']]['native_ctx']}")
    if not isinstance(spec.get("gpuMemoryUtilization"), (int, float)) or not 0.5 <= spec["gpuMemoryUtilization"] <= 0.95:
        errs.append("gpuMemoryUtilization must be between 0.5 and 0.95")
    for k in ("expectedConcurrency", "avgContextTokens"):
        if not isinstance(spec.get(k), int) or spec[k] < 1:
            errs.append(f"{k} must be a positive integer")
    return errs


def rev_of(resolved: dict) -> str:
    return hashlib.sha1(json.dumps(resolved, sort_keys=True).encode()).hexdigest()[:7]


def _sizing_for(spec: dict, gpu: str):
    node_max = max(n.total for n in cl.build(False).nodes if n.gpu == gpu)
    per_replica = math.ceil(spec["expectedConcurrency"] / spec["replicas"])
    args = (spec["model"], gpu)
    rest = (spec["maxModelLen"], spec["gpuMemoryUtilization"], spec["quantization"], per_replica, spec["avgContextTokens"])
    if spec["tensorParallelSize"] != "auto":
        tp = spec["tensorParallelSize"]
        s = sizing.size(args[0], args[1], tp, *rest)
        if tp > node_max:
            s["error"], s["fits"] = f"tensor-parallel {tp} needs one node with {tp} {gpu} GPUs; the largest node has {node_max}", False
        return s, ""
    opts = [s for s in sizing.feasible_tps(*args, *rest) if s["tp"] <= node_max]
    if not opts:
        return sizing.size(args[0], args[1], node_max, *rest), "no tensor-parallel size fits"
    good = [s for s in opts if s["concurrency_ok"]]
    return (good or opts)[0], ""


def _code(s: dict) -> str:
    return "weights_oom" if s["kv_per_gpu_gib"] <= 0 else "kv_oom"


def plan(c: cl.Cluster, spec_in: dict, best_effort: bool = False) -> dict:
    spec = normalise(spec_in)
    out = dict(spec=spec, ok=False, code="", reason="", warnings=[], placements=[], gpus=0, ready=0, desired=spec.get("replicas", 0), sizing=None,
               rev="", pods_after=None)
    errs = validate(spec)
    if errs:
        return {**out, "code": "invalid", "reason": "; ".join(errs)}
    first_fail = None
    for gpu in cl.candidate_types(spec):
        s, why = _sizing_for(spec, gpu)
        if not s["fits"]:
            first_fail = first_fail or dict(code=_code(s) if s["error"] else "no_fit", reason=s["error"] or why, sizing=s)
            continue
        gpus = s["tp"] * spec["replicas"]
        used = c.used(spec["tenant"]) - sum(p.gpus for _, p in c.pods_of(spec["name"]))
        quota = cl.TENANT_QUOTA[spec["tenant"]]
        if used + gpus > quota:
            first_fail = first_fail or dict(code="quota", reason=f"tenant {spec['tenant']} would use {used + gpus} GPUs ({used} other + {gpus} requested), quota is {quota}", sizing=s)
            continue
        trial = c.copy()
        resolved = {**spec, "gpuType": gpu, "tensorParallelSize": s["tp"]}
        rev = rev_of({k: resolved[k] for k in ("model", "gpuType", "tensorParallelSize", "maxModelLen", "gpuMemoryUtilization", "quantization")})
        keep = []
        for n in trial.nodes:
            n.pods = [p for p in n.pods if p.service != spec["name"] or (p.rev == rev and n.healthy)]
            keep += [p.idx for p in n.pods if p.service == spec["name"]]
        missing = spec["replicas"] - len(keep)
        for n in trial.nodes:
            surplus = [p for p in n.pods if p.service == spec["name"]]
            for p in surplus[max(0, len(keep) - spec["replicas"]):] if len(keep) > spec["replicas"] else []:
                n.pods.remove(p)
        placed, notes = cl.place(trial, spec["name"], spec["tenant"], max(missing, 0), s["tp"], gpu, rev, start=max(keep, default=-1) + 1)
        ready = len(trial.pods_of(spec["name"]))
        if placed < max(missing, 0) and not best_effort:
            first_fail = first_fail or dict(code="no_capacity", reason=notes[0], sizing=s)
            continue
        warnings = [] if s["concurrency_ok"] else [
            f"KV cache holds {s['kv_tokens']:,} tokens per replica but {s['needed_tokens']:,} are needed for the expected concurrency"]
        placements = [dict(node=n.id, gpus=p.gpus, replica=p.idx) for n, p in trial.pods_of(spec["name"])]
        return {**out, "ok": placed >= max(missing, 0), "ready": ready, "resolved": resolved, "sizing": s, "warnings": warnings, "placements": placements,
                "gpus": gpus, "rev": rev, "pods_after": trial, "code": "" if placed >= max(missing, 0) else "no_capacity",
                "reason": "" if placed >= max(missing, 0) else notes[0]}
    return {**out, **(first_fail or dict(code="no_fit", reason="no GPU type satisfies the spec"))}


def public(p: dict) -> dict:
    return {k: v for k, v in p.items() if k != "pods_after"}


def commit(c: cl.Cluster, p: dict) -> None:
    c.nodes = p["pods_after"].nodes
    c.services[p["spec"]["name"]] = p["spec"]


def fail_node(c: cl.Cluster, node_id: str, xid: int = 79) -> dict:
    n = c.node(node_id)
    lost = [p for p in n.pods]
    n.healthy, n.xid, n.pods = False, xid, []
    events = [f"{node_id}: NVRM: Xid (PCI:0000:3b:00): {xid}, pid=0, GPU has fallen off the bus",
              f"{node_id}: node marked NotReady, {len(lost)} pod(s) evicted"]
    results = {}
    for name in sorted({p.service for p in lost}):
        p = plan(c, c.services[name], best_effort=True)
        if p["pods_after"] is not None:
            commit(c, p)
        results[name] = dict(ready=p["ready"], desired=p["desired"], lost=sum(1 for q in lost if q.service == name), reason=p["reason"])
        events.append(f"{name}: reconciled to {p['ready']}/{p['desired']} ready" + (f" ({p['reason']})" if p["reason"] else ""))
    return dict(node=node_id, lost=len(lost), services=results, events=events)


def _candidates(spec: dict, p: dict) -> list[dict]:
    s = p["sizing"]
    out = []
    if spec["maxModelLen"] > 2048 and s and s["kv_tokens"] >= 2048:
        out.append({"maxModelLen": max(2048, s["kv_tokens"] // 1024 * 1024)} if p["code"] == "kv_oom" else {"maxModelLen": spec["maxModelLen"] // 2})
    for tp in sizing.TP_CHOICES:
        out.append({"tensorParallelSize": tp})
        out.append({"tensorParallelSize": tp, "replicas": min(16, spec["replicas"] * 2)})
        out.append({"tensorParallelSize": tp, "replicas": spec["replicas"] * 2})
    out.append({"quantization": "fp8", "tensorParallelSize": "auto"})
    out.append({"quantization": "fp8", "tensorParallelSize": max(1, (s["tp"] if s else 2) // 2)})
    for g in sizing.GPUS:
        out.append({"gpuType": g, "tensorParallelSize": "auto"})
        out.append({"gpuType": g})
    for r in range(spec["replicas"] - 1, 0, -1):
        out.append({"replicas": r})
    return out


def options(c: cl.Cluster, spec_in: dict, failed: dict, limit: int = 3) -> list[dict]:
    spec = normalise(spec_in)
    seen, sigs, ranked = set(), set(), []
    for patch in _candidates(spec, failed):
        patch = {k: v for k, v in patch.items() if spec.get(k) != v}
        key = json.dumps(patch, sort_keys=True)
        if not patch or key in seen:
            continue
        seen.add(key)
        trial = {**spec, **patch}
        p = plan(c, trial)
        if not p["ok"]:
            continue
        cost = p["gpus"] * sizing.GPUS[p["resolved"]["gpuType"]]["cost"]
        repinned = bool(spec["gpuType"]) and trial["gpuType"] != spec["gpuType"]
        rank = (trial["replicas"] < spec["replicas"], repinned, not p["sizing"]["concurrency_ok"], trial["maxModelLen"] < spec["maxModelLen"], cost, len(patch))
        sig = (p["resolved"]["gpuType"], p["resolved"]["tensorParallelSize"], trial["replicas"], trial["maxModelLen"], trial["quantization"])
        if sig in sigs:
            continue
        sigs.add(sig)
        ranked.append((rank, dict(patch=patch, gpus=p["gpus"], gpu_type=p["resolved"]["gpuType"], tp=p["resolved"]["tensorParallelSize"],
                                  cost_per_hour=cost, meets_concurrency=p["sizing"]["concurrency_ok"], kv_tokens=p["sizing"]["kv_tokens"],
                                  replicas=trial["replicas"], max_model_len=trial["maxModelLen"])))
    ranked.sort(key=lambda r: r[0])
    return [o for _, o in ranked[:limit]]


def diagnose(c: cl.Cluster, spec_in: dict, node_loss: dict | None = None) -> dict:
    spec = normalise(spec_in)
    if node_loss:
        res = node_loss["services"].get(spec["name"], {})
        degraded = res.get("ready", 0) < res.get("desired", 0)
        failed = dict(plan(c, spec), code="no_capacity") if degraded else {}
        return dict(cause="node_loss", evidence=node_loss["events"], degraded=degraded, owner="provider",
                    options=options(c, spec, failed) if degraded else [],
                    actions=[f"cordon {node_loss['node']} (done by the operator)", "collect nvidia-bug-report.sh and open a provider RMA ticket"])
    p = plan(c, spec)
    if p["ok"]:
        return dict(cause="healthy", evidence=[f"{p['ready']}/{p['desired']} replicas placeable"], degraded=False, owner="none", options=[], actions=[])
    ev = {"kv_oom": [f"vllm: ValueError: {p['sizing']['error']}", f"pod/{spec['name']}-0 CrashLoopBackOff"],
          "weights_oom": [f"vllm: torch.OutOfMemoryError: {p['reason']}", f"pod/{spec['name']}-0 CrashLoopBackOff"],
          "quota": [f"admission: {p['reason']}"], "no_capacity": [f"scheduler: 0 nodes available: {p['reason']}", f"pod/{spec['name']}-0 Pending"],
          "invalid": [f"admission: {p['reason']}"], "no_fit": [p["reason"]]}[p["code"]]
    return dict(cause=p["code"], evidence=ev, degraded=True, owner="config", options=options(c, spec, p), actions=[])

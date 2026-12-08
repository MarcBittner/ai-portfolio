"""Run comparison and the regression gate. All numbers here come from the registry."""
from __future__ import annotations

SLICE_DROP_LIMIT = 0.05
RETURN_DROP_LIMIT = 0.05
CONFIG_KEYS = ("episodes", "alpha", "gamma", "eps_start", "eps_end", "params", "trainer_rev")


def compare(a: dict, b: dict) -> dict:
    if a["domain"] != b["domain"]:
        raise ValueError("runs belong to different domains")
    slices = []
    for name in a["slices"]:
        sa, sb = a["slices"][name], b["slices"][name]
        slices.append({"slice": name, "a": sa["success"], "b": sb["success"],
                       "delta": round(sb["success"] - sa["success"], 3),
                       "hazard_a": sa["hazard_rate"], "hazard_b": sb["hazard_rate"]})
    cfg = {k: {"a": a["config"].get(k), "b": b["config"].get(k)} for k in CONFIG_KEYS
           if a["config"].get(k) != b["config"].get(k)}
    versions = {k: {"a": a[k], "b": b[k]} for k in ("domain_version", "trainer_rev", "dataset_id", "seed")
                if a[k] != b[k]}
    return {
        "a": a["id"], "b": b["id"], "domain": a["domain"],
        "overall": {"success_a": a["overall"]["success"], "success_b": b["overall"]["success"],
                    "return_a": a["overall"]["mean_return"], "return_b": b["overall"]["mean_return"],
                    "steps_a": a["overall"]["mean_steps"], "steps_b": b["overall"]["mean_steps"],
                    "hazard_a": a["overall"]["hazard_rate"], "hazard_b": b["overall"]["hazard_rate"]},
        "slices": slices, "config_diff": cfg, "version_diff": versions,
        "train_seconds": {"a": a["train_seconds"], "b": b["train_seconds"]},
    }


def gate(reference: dict, candidate: dict) -> dict:
    cmp = compare(reference, candidate)
    checks = []
    for s in cmp["slices"]:
        checks.append({"check": f"slice {s['slice']}: success", "reference": s["a"],
                       "candidate": s["b"], "delta": s["delta"], "limit": -SLICE_DROP_LIMIT,
                       "ok": s["delta"] >= -SLICE_DROP_LIMIT, "slice": s["slice"]})
    o = cmp["overall"]
    d = round(o["return_b"] - o["return_a"], 3)
    checks.append({"check": "overall: mean return", "reference": o["return_a"],
                   "candidate": o["return_b"], "delta": d, "limit": -RETURN_DROP_LIMIT,
                   "ok": d >= -RETURN_DROP_LIMIT, "slice": None})
    failing = [c["slice"] or "overall" for c in checks if not c["ok"]]
    return {"reference": reference["id"], "candidate": candidate["id"], "pass": not failing,
            "failing": failing, "checks": checks}

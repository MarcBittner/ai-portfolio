"""NPI burn-in gate: per-GPU disposition from the baseline, then a lot-level verdict."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from .baseline import cv

PASS, REFLASH, RETEST, FAIL = "PASS", "REFLASH", "RETEST", "FAIL"
OWNER = {"memory": "vendor RMA", "silicon_perf": "vendor RMA", "thermal": "datacenter ops",
         "unstable": "platform (extended burn-in)", "stale_firmware": "platform (reflash)"}
STEP = {
    "memory": "Return to vendor with the ECC counters; do not rack.",
    "silicon_perf": "Return to vendor with the three run results; do not rack.",
    "thermal": "Re-run in a different chassis slot; if it throttles there too, treat as silicon.",
    "unstable": "Run the 24 h extended burn-in before deciding.",
    "stale_firmware": "Reflash to the baseline firmware, then repeat the full burn-in.",
}
DISPOSITION = {"memory": FAIL, "silicon_perf": FAIL, "thermal": RETEST, "unstable": RETEST,
               "stale_firmware": REFLASH}


def judge(g: dict[str, Any], base: dict[str, Any]) -> dict[str, Any]:
    m = base["metrics"]
    ev: list[str] = []
    cls = None
    if g["ecc_uncorr"] > 0:
        cls = "memory"
        ev.append(f"{g['ecc_uncorr']} uncorrectable ECC error(s); any is a fail")
    elif g["ecc_corr"] > m["ecc_corr"]["hi"]:
        cls = "memory"
        ev.append(f"correctable ECC {g['ecc_corr']}/h above limit {m['ecc_corr']['hi']}/h "
                  f"(baseline median {m['ecc_corr']['median']}/h)")
    throttled = g["peak_temp"] > m["peak_temp"]["hi"] or g["throttle_pct"] > 5
    if cls is None and throttled:
        cls = "thermal"
        ev.append(f"peak {g['peak_temp']} C (limit {m['peak_temp']['hi']} C), "
                  f"throttled {g['throttle_pct']}% of the run")
    if cls is None and g["fw"] != base["fw"]:
        cls = "stale_firmware"
        ev.append(f"firmware {g['fw']} differs from baseline {base['fw']}")
    low = [n for n in ("tflops", "mem_bw", "pcie") if g[n] < m[n]["lo"]]
    if cls is None and low:
        cls = "silicon_perf"
        for n in low:
            ev.append(f"{n} {g[n]} {m[n]['unit']} below floor {m[n]['lo']} (median {m[n]['median']})")
    if cls is None and cv(g["tflops_runs"]) > base["flaky_cv"]:
        cls = "unstable"
        ev.append(f"runs {g['tflops_runs']} vary {cv(g['tflops_runs']) * 100:.1f}% "
                  f"(limit {base['flaky_cv'] * 100:.0f}%)")
    suppressed = []
    if cls in ("thermal", "stale_firmware") and low:
        suppressed = [f"{n} shortfall not counted separately: explained by {cls.replace('_', ' ')}" for n in low]
    return {"id": g["id"], "rack": g["rack"], "slot": g["slot"], "class": cls,
            "disposition": DISPOSITION.get(cls, PASS) if cls else PASS,
            "owner": OWNER.get(cls, ""), "next": STEP.get(cls, ""),
            "evidence": ev + suppressed}


def qualify(lot: dict[str, Any], base: dict[str, Any]) -> dict[str, Any]:
    rows = [judge(g, base) for g in lot["gpus"]]
    n = len(rows)
    counts = Counter(r["disposition"] for r in rows)
    systemic = []
    fw_hits = [r["id"] for r in rows if r["class"] == "stale_firmware"]
    if len(fw_hits) >= 3:
        racks = sorted({r["rack"] for r in rows if r["class"] == "stale_firmware"})
        systemic.append({"kind": "stale_firmware", "gpus": fw_hits, "racks": racks,
                         "action": "Reflash the whole group in one change, not one ticket per GPU."})
    by_rack: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        if r["class"] in ("memory", "silicon_perf"):
            by_rack[r["rack"]].append(r["id"])
    for rack, ids in sorted(by_rack.items()):
        total = sum(1 for r in rows if r["rack"] == rack)
        if len(ids) >= 3 and len(ids) / total >= 0.5:
            systemic.append({"kind": "rack_concentration", "gpus": ids, "racks": [rack],
                             "action": f"{len(ids)} of {total} GPUs in {rack} fail on hardware: "
                                       "suspect the shipment or that rack's power and cooling, not individual cards."})
    bad = counts[FAIL] + counts[RETEST]
    if any(s["kind"] == "rack_concentration" for s in systemic) or bad / n >= 0.25:
        verdict = "REJECT_LOT"
        why = "hardware failures are concentrated or exceed 25% of the lot: escalate the lot to the vendor"
    elif bad or counts[REFLASH]:
        verdict = "ACCEPT_WITH_HOLDS"
        why = f"{counts[PASS]} of {n} pass now; the rest are held with a named next step"
    else:
        verdict = "ACCEPT"
        why = "every GPU is inside the baseline"
    return {"lot": lot["name"], "title": lot["title"], "sku": lot["sku"], "n": n,
            "counts": {k: counts.get(k, 0) for k in (PASS, REFLASH, RETEST, FAIL)},
            "verdict": verdict, "why": why, "systemic": systemic, "gpus": rows}

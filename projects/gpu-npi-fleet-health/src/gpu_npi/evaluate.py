"""Reproducible eval: the seeded lots against their key, random injected lots, and honest misses."""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from . import baseline, data, fleet, qualify

CLASS_OF = {"slow_silicon": "silicon_perf", "thermal": "thermal", "bad_memory": "memory",
            "bad_memory_lot": "memory", "uncorrectable": "memory", "flaky": "unstable",
            "stale_fw": "stale_firmware"}
RANDOM_LOTS = 40


def _score(lots: list[dict[str, Any]], base: dict[str, Any]) -> dict[str, Any]:
    tp: dict[str, int] = defaultdict(int)
    fp: dict[str, int] = defaultdict(int)
    fn: dict[str, int] = defaultdict(int)
    clean_flagged = clean = 0
    for lot in lots:
        for row in qualify.qualify(lot, base)["gpus"]:
            want = CLASS_OF.get(lot["key"].get(row["id"], ""))
            got = row["class"]
            if want is None:
                clean += 1
                if got:
                    clean_flagged += 1
                    fp[got] += 1
            elif got == want:
                tp[want] += 1
            else:
                fn[want] += 1
                if got:
                    fp[got] += 1
    out = {}
    for c in sorted(set(CLASS_OF.values())):
        r_den, p_den = tp[c] + fn[c], tp[c] + fp[c]
        out[c] = {"recall": round(tp[c] / r_den, 3) if r_den else None,
                  "precision": round(tp[c] / p_den, 3) if p_den else None, "n": r_den}
    return {"classes": out, "healthy_gpus": clean, "healthy_flagged": clean_flagged}


def run() -> dict[str, Any]:
    base = baseline.learn(data.golden())
    seeded = _score([data.lot("lot-a"), data.lot("lot-b")], base)
    injected = _score([data.random_lot(s) for s in range(RANDOM_LOTS)], base)

    gates = {}
    gates["seeded: every seeded fault found with the right class"] = all(
        v["recall"] == 1.0 for v in seeded["classes"].values() if v["recall"] is not None)
    gates["injected: healthy false-positive rate <= 0.5%"] = (
        injected["healthy_flagged"] / injected["healthy_gpus"] <= 0.005)
    gates["injected: recall >= 0.95 per class"] = all(
        v["recall"] >= 0.95 for v in injected["classes"].values() if v["recall"] is not None)
    la = qualify.qualify(data.lot("lot-a"), base)
    lb = qualify.qualify(data.lot("lot-b"), base)
    gates["lot-a accepted with holds, not rejected"] = la["verdict"] == "ACCEPT_WITH_HOLDS"
    gates["lot-b rejected as a lot, one systemic finding"] = (
        lb["verdict"] == "REJECT_LOT" and any(s["kind"] == "rack_concentration" for s in lb["systemic"]))

    fl = data.fleet()
    sc = {r["id"]: r for r in fleet.scan(fl, base)["gpus"]}
    gates["fleet: drift and ECC burst flagged, noisy GPU and the rest healthy"] = (
        {k for k, v in sc.items() if v["state"] != "healthy"} == set(fl["key"]))
    gates["fleet: trend detector fires before the fixed floor"] = (
        sc["p23"]["first_flag_day"] < sc["p23"]["level_flag_day"])

    misses = []
    sub = data.lot("lot-a")["gpus"][1]
    sub["tflops_runs"] = [round(x * 0.985, 1) for x in sub["tflops_runs"]]
    sub["tflops"] = round(sum(sub["tflops_runs"]) / 3, 1)
    sub["ecc_corr"] = 7
    r = qualify.judge(sub, base)
    misses.append({"case": "GPU just inside every limit (ECC 7/h, performance -1.5%) but worse than all "
                   "golden units", "result": r["disposition"],
                   "note": "passes by design; a fixed limit cannot see a marginal part. Tracked as a "
                           "watch item in production instead."})
    return {"baseline_n": base["n"], "k": base["k"], "seeded": seeded, "injected": injected,
            "injected_lots": RANDOM_LOTS, "gates": gates, "all_gates_hold": all(gates.values()),
            "misses": misses,
            "caveat": "Faults and thresholds are authored together: this is a regression guard on "
                      "synthetic data, not a benchmark."}


if __name__ == "__main__":
    res = run()
    print(json.dumps(res, indent=2))
    raise SystemExit(0 if res["all_gates_hold"] else 1)

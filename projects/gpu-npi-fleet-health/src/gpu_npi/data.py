"""Synthetic burn-in results and fleet canary history for one fictional accelerator SKU."""

from __future__ import annotations

import random
from typing import Any

SKU = "accel-80g"
FW = "96.00.5E.00.01"
STALE_FW = "96.00.4A.00.01"
NOMINAL = {
    "tflops": (612.0, 4.0),
    "mem_bw": (1980.0, 12.0),
    "peak_temp": (71.0, 1.6),
    "power": (642.0, 6.0),
    "ecc_corr": (2.0, 1.0),
    "pcie": (55.2, 0.5),
}
DAYS = 14


def _gpu(rng: random.Random, gid: str, rack: str, slot: int) -> dict[str, Any]:
    mean = rng.gauss(*NOMINAL["tflops"])
    runs = [round(mean + rng.gauss(0, 1.0), 1) for _ in range(3)]
    return {
        "id": gid,
        "serial": f"S{rng.randrange(10**7, 10**8)}",
        "rack": rack,
        "slot": slot,
        "fw": FW,
        "tflops_runs": runs,
        "tflops": round(sum(runs) / 3, 1),
        "mem_bw": round(rng.gauss(*NOMINAL["mem_bw"]), 1),
        "peak_temp": round(rng.gauss(*NOMINAL["peak_temp"]), 1),
        "throttle_pct": round(abs(rng.gauss(0.3, 0.2)), 1),
        "power": round(rng.gauss(*NOMINAL["power"]), 1),
        "ecc_corr": max(0, round(rng.gauss(*NOMINAL["ecc_corr"]))),
        "ecc_uncorr": 0,
        "pcie": round(rng.gauss(*NOMINAL["pcie"]), 1),
    }


def _scale_runs(g: dict[str, Any], f: float) -> None:
    g["tflops_runs"] = [round(x * f, 1) for x in g["tflops_runs"]]
    g["tflops"] = round(sum(g["tflops_runs"]) / 3, 1)


def inject(g: dict[str, Any], kind: str) -> None:
    if kind == "slow_silicon":
        _scale_runs(g, 0.91)
        g["mem_bw"] = round(g["mem_bw"] * 0.97, 1)
    elif kind == "thermal":
        g["peak_temp"] = 88.5
        g["throttle_pct"] = 14.0
        _scale_runs(g, 0.93)
    elif kind == "bad_memory":
        g["ecc_corr"] = 140
    elif kind == "bad_memory_lot":
        g["ecc_corr"] = 60 + (int(g["id"][1:]) % 5) * 7
    elif kind == "uncorrectable":
        g["ecc_uncorr"] = 1
    elif kind == "flaky":
        m = g["tflops"]
        g["tflops_runs"] = [round(m * 1.0, 1), round(m * 0.955, 1), round(m * 1.045, 1)]
        g["tflops"] = round(sum(g["tflops_runs"]) / 3, 1)
    elif kind == "stale_fw":
        g["fw"] = STALE_FW
    elif kind == "decoy_perf":
        _scale_runs(g, 0.982)
    elif kind == "decoy_temp":
        g["peak_temp"] = 74.5
        g["ecc_corr"] = 5
    else:
        raise ValueError(kind)


def golden() -> list[dict[str, Any]]:
    rng = random.Random(11)
    return [_gpu(rng, f"ref{i:02d}", "ref", i) for i in range(32)]


LOTS: dict[str, dict[str, Any]] = {
    "lot-a": {
        "title": "Lot A: 24 GPUs, one rack of stale firmware, a few individual faults",
        "seed": 21,
        "faults": {
            "g03": "stale_fw", "g04": "stale_fw", "g05": "stale_fw",
            "g07": "slow_silicon", "g11": "thermal", "g15": "bad_memory", "g19": "flaky",
            "g09": "decoy_perf", "g21": "decoy_temp",
        },
    },
    "lot-b": {
        "title": "Lot B: 24 GPUs, memory errors concentrated in one rack",
        "seed": 22,
        "faults": {
            **{f"g{i:02d}": "bad_memory_lot" for i in range(9, 15)},
            "g02": "slow_silicon", "g20": "uncorrectable",
        },
    },
}


def lot(name: str) -> dict[str, Any]:
    spec = LOTS[name]
    rng = random.Random(spec["seed"])
    gpus = [_gpu(rng, f"g{i:02d}", f"r{i // 8 + 1}", i % 8) for i in range(24)]
    for g in gpus:
        if g["id"] in spec["faults"]:
            inject(g, spec["faults"][g["id"]])
    return {"name": name, "title": spec["title"], "sku": SKU, "gpus": gpus, "key": dict(spec["faults"])}


def random_lot(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    gpus = [_gpu(rng, f"g{i:02d}", f"r{i // 8 + 1}", i % 8) for i in range(24)]
    kinds = ["slow_silicon", "thermal", "bad_memory", "uncorrectable", "flaky", "stale_fw"]
    key: dict[str, str] = {}
    for g in rng.sample(gpus, rng.randint(2, 5)):
        k = rng.choice(kinds)
        inject(g, k)
        key[g["id"]] = k
    return {"name": f"rand-{seed}", "title": "random", "sku": SKU, "gpus": gpus, "key": key}


def fleet(seed: int = 5) -> dict[str, Any]:
    """40 production GPUs, 14 daily canary readings each; four seeded behaviours."""
    rng = random.Random(seed)
    out = []
    for i in range(40):
        gid = f"p{i:02d}"
        base = rng.gauss(*NOMINAL["tflops"])
        sd = 3.0 if gid == "p12" else 0.8
        tf, ecc, temp = [], [], []
        for d in range(DAYS):
            v = base + rng.gauss(0, sd)
            if gid == "p23" and d >= 3:
                v -= (d - 2) * 2.1
            tf.append(round(v, 1))
            e = max(0, round(rng.gauss(2, 1)))
            if gid == "p31" and d >= 10:
                e = 60 + (d - 10) * 25
            ecc.append(e)
            temp.append(round(rng.gauss(71, 1.0), 1))
        out.append({"id": gid, "rack": f"r{i // 10 + 1}", "tflops": tf, "ecc_corr": ecc, "peak_temp": temp})
    return {"sku": SKU, "days": DAYS, "gpus": out,
            "key": {"p23": "drift", "p31": "ecc_burst"}, "decoys": ["p12"]}

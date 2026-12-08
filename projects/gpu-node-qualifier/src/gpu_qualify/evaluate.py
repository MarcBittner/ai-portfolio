"""Offline eval: seeded cluster vs answer key, plus randomised fault-injection fleets."""

from __future__ import annotations

import json
import random
from typing import Any

from .analyse import analyse_fleet
from .changes import Store
from .data import CLASSES, DECOYS, SEEDED, answer_key, build_fleet, default_fleet

GATE_RECALL = 1.0
GATE_PRECISION = 0.95


def _score(pairs: list[tuple[set[str], set[str]]]) -> dict[str, Any]:
    per: dict[str, dict[str, float | int | None]] = {}
    for c in [*CLASSES, "healthy"]:
        tp = sum(1 for t, g in pairs if c in t and c in g)
        fn = sum(1 for t, g in pairs if c in t and c not in g)
        fp = sum(1 for t, g in pairs if c not in t and c in g)
        per[c] = {
            "n": tp + fn,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None,
        }
    return per


def _seeded() -> dict[str, Any]:
    key = answer_key()
    res = analyse_fleet(default_fleet())
    got = {n["node"]: set(n["classes"]) for n in res["nodes"]}
    pairs = [({key[n]}, got[n]) for n in key]
    wrong = [{"node": n, "truth": key[n], "got": sorted(got[n])} for n in key if got[n] != {key[n]}]
    return {"nodes": len(key), "per_class": _score(pairs), "wrong": wrong, "decoys": sorted(DECOYS)}


def _generated(seeds: int = 40) -> dict[str, Any]:
    pairs: list[tuple[set[str], set[str]]] = []
    wrong = []
    for s in range(seeds):
        rng = random.Random(1000 + s)
        ids = rng.sample([f"n{i:02d}" for i in range(1, 9)], 5)
        faults = {
            i: (rng.choice([*CLASSES, "benign_sbe", "app_xid"]), rng.randrange(8)) for i in ids
        }
        faults = {i: (f, None if f == "image_drift" else g) for i, (f, g) in faults.items()}
        res = analyse_fleet(build_fleet(s, faults))
        for n in res["nodes"]:
            f = faults.get(n["node"], ("healthy", 0))[0]
            truth = f if f in CLASSES else "healthy"
            pairs.append(({truth}, set(n["classes"])))
            if set(n["classes"]) != {truth}:
                wrong.append({"seed": s, "node": n["node"], "truth": truth, "got": n["classes"]})
    return {
        "nodes": len(pairs),
        "per_class": _score(pairs),
        "wrong": wrong[:10],
        "wrong_count": len(wrong),
    }


def _hard() -> list[dict[str, Any]]:
    """Faults below the rule thresholds: reported as misses, not gated."""
    rows = []
    f = build_fleet(3, {})
    g = f["nodes"][0]["gpus"][2]
    g["nvlink_crc"]["7"] = 640
    g["bandwidth_gbs"] = 300
    g2 = f["nodes"][1]["gpus"][4]
    g2["temp_c"] = 83
    g2["throttle"] = ["sw_power_cap"]
    got = {n["node"]: n["classes"] for n in analyse_fleet(f)["nodes"]}
    rows.append(
        {
            "case": "NVLink CRC 640 (below 1000) with bandwidth at 300 GB/s",
            "truth": "nvlink_degraded",
            "got": got["n01"],
        }
    )
    rows.append(
        {
            "case": "83 C with power-cap throttle (below 85 C)",
            "truth": "thermal_throttle",
            "got": got["n02"],
        }
    )
    return rows


def _gates() -> list[dict[str, Any]]:
    s = Store()
    rows = []
    c = s.propose("drain", ["n03"], "drain n03")
    try:
        s.apply(c["id"])
        rows.append({"case": "apply without approval is refused", "ok": False})
    except PermissionError:
        rows.append({"case": "apply without approval is refused", "ok": True})
    c = s.propose("drain", [f"n0{i}" for i in (1, 2, 3, 4)], "drain rack r1")
    rows.append({"case": "drain of half the cluster is blocked", "ok": c["status"] == "blocked"})
    ok = False
    try:
        s.decide(c["id"], True, "eval")
    except ValueError:
        ok = True
    rows.append({"case": "a blocked change cannot be approved", "ok": ok})
    for nid in ("n03", "n05", "n06"):
        x = s.propose("drain", [nid], f"drain {nid}")
        s.decide(x["id"], True, "eval")
        s.apply(x["id"])
    x = s.propose("drain", ["n07"], "drain n07")
    rows.append(
        {"case": "fourth node drain is blocked once three are out", "ok": x["status"] == "blocked"}
    )
    return rows


def run() -> dict[str, Any]:
    seeded, gen, gates, hard = _seeded(), _generated(), _gates(), _hard()
    recall = [v["recall"] for v in seeded["per_class"].values() if v["recall"] is not None]
    prec = [v["precision"] for v in gen["per_class"].values() if v["precision"] is not None]
    gate = (
        not seeded["wrong"]
        and min(recall) >= GATE_RECALL
        and min(prec) >= GATE_PRECISION
        and all(g["ok"] for g in gates)
    )
    return {
        "gate_pass": gate,
        "seeded": seeded,
        "generated": gen,
        "gates": gates,
        "hard": hard,
        "note": "Cases are authored alongside the rules: a regression guard, not a benchmark.",
        "seeded_faults": {k: v[0] for k, v in SEEDED.items()},
    }


if __name__ == "__main__":
    r = run()
    print(json.dumps(r, indent=2))
    raise SystemExit(0 if r["gate_pass"] else 1)

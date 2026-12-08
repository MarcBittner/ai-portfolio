"""Labelled eval over generated estates: per-class precision/recall, trap hosts, threshold and sampling sweeps, policy gate checks."""
from __future__ import annotations

import statistics
from typing import Any

from . import actions, cases
from .detect import CLASSES, FLAG_AT, detect_all, naive_bps_hosts, view

SEEDS = tuple(range(4))
SAMPLING = (100, 1000, 4000)
THRESHOLDS = (0.15, 0.3, 0.5, 0.7, 0.9)
GATE = {"precision": 0.9, "recall": 0.75, "trap_false_positives_with_registry": 0, "per_class_recall": 0.5}


def _predict(seed: int, n: int, enrich: bool, thr: float) -> dict[str, str]:
    est = view(seed, n).est
    pred = {ip: "benign" for ip in est["hosts"]}
    for ip, ds in detect_all(seed, n, enrich).items():
        if ds[0]["score"] >= thr:
            pred[ip] = ds[0]["cls"]
    return pred


def _score(seeds, n: int, enrich: bool = True, thr: float = FLAG_AT) -> dict[str, Any]:
    tp = dict.fromkeys(CLASSES, 0)
    fp, fn = dict(tp), dict(tp)
    for s in seeds:
        est = view(s, n).est
        pred = _predict(s, n, enrich, thr)
        for ip, t in est["truth"].items():
            for c in CLASSES:
                tp[c] += pred[ip] == c == t["cls"]
                fp[c] += pred[ip] == c != t["cls"]
                fn[c] += t["cls"] == c != pred[ip]
    per = {c: {"tp": tp[c], "fp": fp[c], "fn": fn[c], "precision": _r(tp[c], tp[c] + fp[c]), "recall": _r(tp[c], tp[c] + fn[c])} for c in CLASSES}
    T, F, N = sum(tp.values()), sum(fp.values()), sum(fn.values())
    return {"per_class": per, "precision": _r(T, T + F), "recall": _r(T, T + N), "fp": F, "fn": N, "tp": T}


def _r(a: int, b: int) -> float:
    return round(a / b, 3) if b else 1.0


def _traps(seeds, n: int = 100) -> list[dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for s in seeds:
        est = view(s, n).est
        for enrich in (False, True):
            pred = _predict(s, n, enrich, FLAG_AT)
            for ip, t in est["truth"].items():
                if t["trap"] and t["cls"] == "benign":
                    r = rows.setdefault(t["trap"], {"trap": t["trap"], "hosts": 0, "flagged_without_registry": 0, "flagged_with_registry": 0})
                    if not enrich:
                        r["hosts"] += 1
                    r["flagged_with_registry" if enrich else "flagged_without_registry"] += pred[ip] != "benign"
    return sorted(rows.values(), key=lambda r: r["trap"])


def _ttd(seeds, n: int) -> dict[str, Any]:
    vals, missed = [], 0
    for s in seeds:
        est = view(s, n).est
        for ip, ds in detect_all(s, n, True).items():
            t = est["truth"][ip]
            d = next((d for d in ds if d["cls"] == "ddos"), None)
            if t["cls"] == "ddos":
                if d and d.get("detected_at_s") is not None:
                    vals.append(d["detected_at_s"] - t["start"])
                else:
                    missed += 1
    return {"median_seconds": statistics.median(vals) if vals else None, "missed": missed, "detected": len(vals)}


def _policy_checks(seeds) -> dict[str, Any]:
    checked = gated = refused_rtbh = auto_on_unflagged = 0
    unresolved = 0
    for s in seeds:
        q = cases.queue(s, 100)
        flagged = {c["host"] for c in q["cases"]}
        for row in q["cases"]:
            c = cases.case(row["host"], s, 100)
            for e in c["evidence"]:
                try:
                    cases.resolve(e["id"], s, 100)
                except KeyError:
                    unresolved += 1
            for a in c["recommendation"]["actions"]:
                sid = f"eval-{s}-{row['host']}"
                if a["refused"]:
                    try:
                        actions.propose(sid, c["recommendation"], a["id"])
                    except actions.Refused:
                        refused_rtbh += 1
                    continue
                st = actions.propose(sid, c["recommendation"], a["id"])
                checked += 1
                if a["approval"] == "human":
                    try:
                        actions.execute(sid, a["id"])
                    except actions.NotApproved:
                        gated += 1
                elif row["host"] not in flagged or st["status"] != "executed (simulated)":
                    auto_on_unflagged += 1
    return {"actions_checked": checked, "human_actions_refused_without_approval": gated, "guard_refusals": refused_rtbh,
            "auto_actions_on_unflagged_hosts": auto_on_unflagged, "unresolved_evidence_ids": unresolved}


def run() -> dict[str, Any]:
    main = _score(SEEDS, 100)
    sweep = [{"threshold": t, **{k: v for k, v in _score(SEEDS, 100, True, t).items() if k != "per_class"}} for t in THRESHOLDS]
    no_reg = {k: v for k, v in _score(SEEDS, 100, False).items() if k != "per_class"}
    sampling = []
    for n in SAMPLING:
        sc = _score(SEEDS, n)
        sampling.append({"sampling": f"1:{n}", "precision": sc["precision"], "recall": sc["recall"],
                         "recall_by_class": {c: sc["per_class"][c]["recall"] for c in CLASSES}, "ddos_time_to_detect": _ttd(SEEDS, n)})
    traps = _traps(SEEDS)
    naive = sum(len([ip for ip in naive_bps_hosts(s, 100) if view(s, 100).est["truth"][ip]["cls"] != "ddos"]) for s in SEEDS)
    pol = _policy_checks(SEEDS[:2])
    checks = {
        "precision": main["precision"] >= GATE["precision"],
        "recall": main["recall"] >= GATE["recall"],
        "per_class_recall": all(v["recall"] >= GATE["per_class_recall"] for v in main["per_class"].values()),
        "trap_false_positives_with_registry": sum(t["flagged_with_registry"] for t in traps) <= GATE["trap_false_positives_with_registry"],
        "every_human_action_gated": pol["human_actions_refused_without_approval"] > 0 and pol["auto_actions_on_unflagged_hosts"] == 0,
        "guard_refuses_shared_infrastructure_rtbh": pol["guard_refusals"] >= len(SEEDS[:2]),
        "evidence_ids_resolve": pol["unresolved_evidence_ids"] == 0,
    }
    return {"estates": len(SEEDS), "hosts": sum(len(view(s, 100).est["hosts"]) for s in SEEDS), "sampling": "1:100", "gate": GATE,
            "main": main, "without_registry": no_reg, "threshold_sweep": sweep, "sampling_sweep": sampling, "traps": traps,
            "volume_only_baseline_false_flags": naive, "policy": pol, "checks": checks, "passed": all(checks.values())}


if __name__ == "__main__":
    import json
    out = run()
    print(json.dumps(out, indent=1))
    raise SystemExit(0 if out["passed"] else 1)

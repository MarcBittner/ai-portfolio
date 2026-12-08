"""Score a run against the seeded ground truth. The agent never reads truth.py."""
from __future__ import annotations

import sys

from gateway_appsec.agent import ALL_WORKERS, DYNAMIC_WORKERS, STATIC_WORKERS, Run
from gateway_appsec.truth import DECOYS, GROUND_TRUTH

GATE = {"precision": 0.95, "recall": 0.90, "decoys": 0}
MODES = {
    "verify": ("verify", ALL_WORKERS),
    "naive": ("naive", ALL_WORKERS),
    "static_only": ("verify", STATIC_WORKERS),
    "dynamic_only": ("verify", DYNAMIC_WORKERS),
}


def score(run: Run, label: str | None = None) -> dict:
    seeds = {(s.cls, s.loc): s for s in GROUND_TRUTH}
    decoys = {(d.cls, d.loc) for d in DECOYS}
    reported = run.reported()
    tp, fp, decoy_hits, matched = [], [], [], set()
    for f in reported:
        k = (f["cls"], f["loc"])
        if k in seeds and k not in matched:
            matched.add(k)
            tp.append(f)
        else:
            fp.append(f)
            if k in decoys:
                decoy_hits.append(f)
    sev_ok = sum(f["severity"] == seeds[(f["cls"], f["loc"])].severity for f in tp)
    precision = len(tp) / len(reported) if reported else 1.0
    recall = len(tp) / len(GROUND_TRUTH)
    return {
        "mode": label or run.mode, "seeded": len(GROUND_TRUTH), "decoys_total": len(DECOYS), "reported": len(reported),
        "true_positives": len(tp), "false_positives": len(fp), "decoys_reported": len(decoy_hits),
        "precision": round(precision, 3), "recall": round(recall, 3),
        "severity_agreement": round(sev_ok / len(tp), 3) if tp else 0.0,
        "missed": [f"{s.id} {s.title}" for s in GROUND_TRUTH if (s.cls, s.loc) not in matched],
        "false_positive_titles": [f"{f['title']} ({f['loc']})" for f in fp],
        "requests": run.guard.used, "blocked": run.blocked,
        "gate_pass": precision >= GATE["precision"] and recall >= GATE["recall"] and len(decoy_hits) <= GATE["decoys"],
    }


def evaluate() -> dict:
    out = {}
    for label, (mode, workers) in MODES.items():
        r = Run(mode=mode, delay=0, workers=workers)
        r.execute()
        out[label] = score(r, label)
    out["gate"] = GATE
    return out


def main() -> int:
    res = evaluate()
    print(f"{'mode':13} {'reported':>8} {'TP':>3} {'FP':>3} {'decoys':>6} {'precision':>9} {'recall':>6} {'sev':>5} gate")
    for m in MODES:
        r = res[m]
        print(f"{m:13} {r['reported']:8} {r['true_positives']:3} {r['false_positives']:3} {r['decoys_reported']:6} "
              f"{r['precision']:9.3f} {r['recall']:6.3f} {r['severity_agreement']:5.2f} {'PASS' if r['gate_pass'] else 'FAIL'}")
    return 0 if res["verify"]["gate_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

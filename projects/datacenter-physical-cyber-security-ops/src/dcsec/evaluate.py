"""Score a run against the seeded ground truth. The agent never reads GROUND_TRUTH."""
from __future__ import annotations

import sys

from dcsec.agent import Run
from dcsec.site import DECOYS, GROUND_TRUTH

GATE = {"precision": 0.95, "recall": 0.90, "decoys": 0}


def score(run: Run) -> dict:
    seeds = {(s.cls, s.asset): s for s in GROUND_TRUTH}
    decoys = {(d.cls, d.asset) for d in DECOYS}
    tp, fp, decoy_hits, matched = [], [], [], set()
    reported = run.reported()
    for f in reported:
        k = (f["cls"], f["asset"])
        if k in seeds and k not in matched:
            matched.add(k)
            tp.append(f)
        else:
            fp.append(f)
            if k in decoys:
                decoy_hits.append(f)
    classes: dict[str, dict] = {}
    for s in GROUND_TRUTH:
        c = classes.setdefault(s.cls, {"seeded": 0, "found": 0})
        c["seeded"] += 1
        c["found"] += (s.cls, s.asset) in matched
    sev_ok = sum(1 for f in tp if f["severity"] == seeds[(f["cls"], f["asset"])].severity)
    precision = len(tp) / len(reported) if reported else 1.0
    recall = len(tp) / len(GROUND_TRUTH)
    return {
        "mode": run.mode, "seeded": len(GROUND_TRUTH), "decoys_total": len(DECOYS), "reported": len(reported),
        "true_positives": len(tp), "false_positives": len(fp), "decoys_reported": len(decoy_hits),
        "precision": round(precision, 3), "recall": round(recall, 3),
        "severity_agreement": round(sev_ok / len(tp), 3) if tp else 0.0,
        "missed": [s.id + " " + s.title for s in GROUND_TRUTH if (s.cls, s.asset) not in matched],
        "false_positive_titles": [f["title"] for f in fp], "classes": classes,
        "requests": run.guard.used, "blocked": run.blocked,
        "gate_pass": precision >= GATE["precision"] and recall >= GATE["recall"]
        and len(decoy_hits) <= GATE["decoys"],
    }


def evaluate() -> dict:
    out = {}
    for mode in ("verify", "naive"):
        r = Run(mode=mode, delay=0, use_llm=False)
        r.execute()
        out[mode] = score(r)
    out["gate"] = GATE
    return out


def main() -> int:
    res = evaluate()
    print(f"{'mode':8} {'reported':>8} {'TP':>3} {'FP':>3} {'decoys':>6} {'precision':>9} {'recall':>6} gate")
    for m in ("verify", "naive"):
        r = res[m]
        print(f"{m:8} {r['reported']:8} {r['true_positives']:3} {r['false_positives']:3} "
              f"{r['decoys_reported']:6} {r['precision']:9.3f} {r['recall']:6.3f} "
              f"{'PASS' if r['gate_pass'] else 'FAIL'}")
    return 0 if res["verify"]["gate_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

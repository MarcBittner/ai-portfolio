"""Score a run against the seeded ground truth. The agent never reads GROUND_TRUTH."""
from __future__ import annotations

import sys

from platsec.agent import Run
from platsec.target import DECOYS, GROUND_TRUTH

GATE = {"precision": 0.95, "recall": 0.90, "decoys": 0}


def _key(cls: str, path: str) -> tuple[str, str]:
    return cls, path


def score(run: Run) -> dict:
    seeds = {_key(s.cls, s.path): s for s in GROUND_TRUTH}
    decoys = {_key(d.cls, d.path): d for d in DECOYS}
    reported = run.reported()
    tp, fp, decoy_hits, matched = [], [], [], set()
    for f in reported:
        k = _key(f["cls"], f["path"])
        if k in seeds and k not in matched:
            matched.add(k)
            tp.append(f)
        elif k in decoys:
            decoy_hits.append(f)
            fp.append(f)
        else:
            fp.append(f)
    classes: dict[str, dict] = {}
    for s in GROUND_TRUTH:
        c = classes.setdefault(s.cls, {"seeded": 0, "found": 0})
        c["seeded"] += 1
        c["found"] += _key(s.cls, s.path) in matched
    sev_ok = sum(1 for f in tp if f["severity"] == seeds[_key(f["cls"], f["path"])].severity)
    precision = len(tp) / len(reported) if reported else 1.0
    recall = len(tp) / len(GROUND_TRUTH)
    tm = run.threat_model()
    seeded_classes = {s.cls for s in GROUND_TRUTH}
    linked = {c for t in tm["threats"] if t["confirmed_by"] for c in t["classes"]}
    return {
        "threat_class_coverage": round(len(seeded_classes & linked) / len(seeded_classes), 3),
        "threats": len(tm["threats"]), "threats_confirmed": tm["confirmed"],
        "mode": run.mode, "seeded": len(GROUND_TRUTH), "decoys_total": len(DECOYS),
        "reported": len(reported), "true_positives": len(tp), "false_positives": len(fp),
        "decoys_reported": len(decoy_hits), "precision": round(precision, 3), "recall": round(recall, 3),
        "severity_agreement": round(sev_ok / len(tp), 3) if tp else 0.0,
        "missed": [s.id + " " + s.title for s in GROUND_TRUTH if _key(s.cls, s.path) not in matched],
        "false_positive_titles": [f["title"] for f in fp],
        "classes": classes, "requests": run.guard.used, "blocked": run.blocked,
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

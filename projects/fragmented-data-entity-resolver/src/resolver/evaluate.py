"""Pairwise precision/recall against the answer key, per source pair, with a regression gate.

Offline and exact: the proposer used here is the rule-based one, never a live model.
`python -m resolver.evaluate` prints the table and exits 1 if a gate floor is broken.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from resolver.engine import Engine, clusters, pairs_in
from resolver.rules import MERGE, REVIEW

GATE = json.loads((Path(__file__).parent / "gate.json").read_text())


def _prf(pred: set, truth: set) -> dict:
    tp = len(pred & truth)
    p = tp / len(pred) if pred else 1.0
    r = tp / len(truth) if truth else 1.0
    return {
        "precision": round(p, 4),
        "recall": round(r, 4),
        "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
        "tp": tp,
        "fp": len(pred - truth),
        "fn": len(truth - pred),
    }


def _klass(e: Engine, pair: tuple[str, str]) -> str:
    sa, sb = (e.toks[i].source for i in pair)
    return "same source" if sa == sb else " + ".join(sorted((sa, sb)))


def _predict(e: Engine, mode: str) -> set[tuple[str, str]]:
    merges = {(p.a, p.b) for p in e.pairs.values() if p.decision == MERGE}
    for p in e.by_decision(REVIEW):
        if mode == "rules + proposer" and e.prompt.heuristic(p).verdict == "merge":
            merges.add((p.a, p.b))
        if mode == "rules + proposer + reviewer" and (p.a, p.b) in e.truth:
            merges.add((p.a, p.b))
    return pairs_in(clusters([r.id for r in e.ds.records], merges))


def run_eval(e: Engine | None = None) -> dict:
    e = e or Engine()
    gate = e.gate or GATE
    out: dict = {"modes": {}, "gate": gate}
    for mode in ("rules only", "rules + proposer", "rules + proposer + reviewer"):
        pred = _predict(e, mode)
        row = {"overall": _prf(pred, e.truth), "classes": {}}
        for k in sorted({_klass(e, p) for p in e.truth | pred}):
            row["classes"][k] = _prf(
                {p for p in pred if _klass(e, p) == k}, {p for p in e.truth if _klass(e, p) == k}
            )
        row["false_positives_by_trap"] = {}
        for a, b in pred - e.truth:
            t = e.ds.trap_of[a] or e.ds.trap_of[b] or "none"
            row["false_positives_by_trap"][t] = row["false_positives_by_trap"].get(t, 0) + 1
        out["modes"][mode] = row
    grey = e.by_decision(REVIEW)
    props = [(p, e.prompt.heuristic(p).verdict) for p in grey]
    committed = [(p, v) for p, v in props if v != "unsure"]
    out["grey_zone"] = {
        "pairs": len(grey),
        "proposer_committed": len(committed),
        "proposer_correct": sum(1 for p, v in committed if (v == "merge") == ((p.a, p.b) in e.truth)),
        "left_for_human": len(grey) - len(committed),
    }
    out["gate_failures"] = [
        f"{m}: {k} {out['modes'][m]['overall'][k]} < {floor}"
        for m, floors in gate["modes"].items()
        for k, floor in floors.items()
        if out["modes"][m]["overall"][k] < floor
    ]
    gz = out["grey_zone"]
    if (
        gz["proposer_committed"]
        and gz["proposer_correct"] / gz["proposer_committed"] < gate["proposer_accuracy"]
    ):
        out["gate_failures"].append(f"proposer accuracy {gz['proposer_correct']}/{gz['proposer_committed']}")
    return out


def main() -> int:
    r = run_eval()
    for m, row in r["modes"].items():
        o = row["overall"]
        print(f"{m:30s} P={o['precision']:.3f} R={o['recall']:.3f} F1={o['f1']:.3f}")
        for k, c in row["classes"].items():
            print(
                f"   {k:20s} P={c['precision']:.3f} R={c['recall']:.3f} tp={c['tp']} fp={c['fp']} fn={c['fn']}"
            )
    print("grey zone", r["grey_zone"])
    for f in r["gate_failures"]:
        print("GATE FAIL", f)
    return 1 if r["gate_failures"] else 0


if __name__ == "__main__":
    sys.exit(main())

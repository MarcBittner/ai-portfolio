"""Per-class precision and recall against injected breaks on unseen seeds."""

from __future__ import annotations

import sys

from . import pipeline, samples

SEEDS = (101, 202, 303)


def evaluate() -> dict:
    tally = {k: [0, 0, 0] for k in samples.BREAKS}
    blocked_drift = 0
    for seed in SEEDS:
        data = samples.make(seed=seed)
        report = pipeline.run(data["blotter"], data["broker"])
        for kind in samples.BREAKS:
            got = {b["trade_id"] for b in report["breaks"] if b["kind"] == kind}
            want = set(data["truth"][kind])
            tally[kind][0] += len(got & want)
            tally[kind][1] += len(got - want)
            tally[kind][2] += len(want - got)
        drift = samples.make(seed=seed, drift=True)
        blocked_drift += pipeline.run(drift["blotter"], drift["broker"])["status"] == "blocked"
    classes = [{"kind": k, "injected": tp + fn,
                "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
                "recall": round(tp / (tp + fn), 3) if tp + fn else 0.0}
               for k, (tp, fp, fn) in tally.items()]
    passed = (all(c["precision"] == 1 and c["recall"] == 1 for c in classes)
              and blocked_drift == len(SEEDS))
    return {"classes": classes, "drifted_exports_blocked": f"{blocked_drift}/{len(SEEDS)}",
            "passed": passed}


def main() -> int:
    r = evaluate()
    for c in r["classes"]:
        print(f"{c['kind']:20} injected {c['injected']:3}  precision {c['precision']:.3f}  "
              f"recall {c['recall']:.3f}")
    print(f"drifted exports blocked: {r['drifted_exports_blocked']}")
    print("PASS" if r["passed"] else "FAIL")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

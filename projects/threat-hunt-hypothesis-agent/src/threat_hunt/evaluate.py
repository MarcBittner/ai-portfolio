"""Score every hunt against the seeded ground truth and grade each hunt report.

    python -m threat_hunt.evaluate      # prints the table, writes eval-report.md, exits 1 on a gate miss
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import agent
from .data import DECOYS, HOSTS, TRUTH
from .detect import backtest
from .hunts import HUNTS

GATE = {"precision": 0.95, "recall": 0.95, "decoys_reported": 0}
RUBRIC = [
    ("hypothesis_mapped", "Hypothesis names an ATT&CK technique"),
    ("sources_justified", "Queries span two sources, or one with a stated reason"),
    ("evidence_reproducible", "Every finding's evidence re-queries to exactly those rows"),
    ("lookalikes_dismissed", "Benign look-alikes are dismissed with a stated reason"),
    ("severity_reasoned", "Every finding states why it is ranked where it is"),
    ("detection_measured", "A detection was drafted and its false-positive rate measured"),
]


def run_hunt(hid: str) -> agent.Run:
    run = agent.start(f"Hunt {hid}", HOSTS, visitor=f"eval-{hid}")
    while not run.done:
        agent.step(run)
    return run


def grade(run: agent.Run) -> dict:
    h = run.hunt
    sources = {q.source for q in h.queries}
    ok_repro = True
    for f in run.findings:
        want = {e["id"] for e in f["evidence"]}
        got = {r["id"] for sql in f["repro_sql"] for r in agent.repro_rows(sql)}
        ok_repro &= want == got and bool(want)
    decoys = [d for d in DECOYS if d.hunt == h.id]
    dismissed_ents = {d["entity"] for d in run.dismissed}
    bt = backtest(h.id, True)
    checks = {
        "hypothesis_mapped": bool(h.technique),
        "sources_justified": len(sources) >= 2 or bool(h.queries[0].why),
        "evidence_reproducible": ok_repro,
        "lookalikes_dismissed": all(d.entity in dismissed_ents for d in decoys)
        and all(d["dismissed"] for d in run.dismissed),
        "severity_reasoned": all(f["reason"] for f in run.findings),
        "detection_measured": bt["alerts"] > 0 and bt["fp_rate"] == 0.0,
    }
    return {"score": sum(checks.values()), "of": len(checks), "checks": checks}


def evaluate() -> dict:
    rows, tp_all, fp_all, fn_all, decoys_reported = [], 0, 0, 0, 0
    for hid in HUNTS:
        run = run_hunt(hid)
        truth = {t.entity for t in TRUTH if t.hunt == hid}
        found = {f["entity"] for f in run.findings}
        decoys = {d.entity for d in DECOYS if d.hunt == hid}
        tp, fp, fn = len(found & truth), len(found - truth), len(truth - found)
        tp_all, fp_all, fn_all = tp_all + tp, fp_all + fp, fn_all + fn
        decoys_reported += len(found & decoys)
        draft, tuned = backtest(hid, False), backtest(hid, True)
        rows.append({"hunt": hid, "title": HUNTS[hid].title, "technique": HUNTS[hid].technique,
                     "truth": len(truth), "tp": tp, "fp": fp, "fn": fn,
                     "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
                     "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0,
                     "draft_fp_rate": draft["fp_rate"], "tuned_fp_rate": tuned["fp_rate"],
                     "grade": grade(run)})
    overall = {"precision": round(tp_all / (tp_all + fp_all), 3), "recall": round(tp_all / (tp_all + fn_all), 3),
               "decoys_reported": decoys_reported, "true_issues": len(TRUTH), "decoys": len(DECOYS)}
    d_tp = sum(1 for _ in HUNTS)
    draft_fp = sum(r["draft_fp_rate"] > 0 for r in rows)
    gate = (overall["precision"] >= GATE["precision"] and overall["recall"] >= GATE["recall"]
            and overall["decoys_reported"] == GATE["decoys_reported"])
    return {"per_hunt": rows, "overall": overall, "gate": GATE, "gate_pass": gate,
            "rubric": [{"id": i, "label": label} for i, label in RUBRIC],
            "drafts_with_false_positives": draft_fp, "hunts": d_tp}


def to_markdown(e: dict) -> str:
    o = e["overall"]
    out = [f"# Eval report\n\nPrecision {o['precision']}, recall {o['recall']}, decoys reported {o['decoys_reported']} "
           f"(gate: {'PASS' if e['gate_pass'] else 'FAIL'}). {o['true_issues']} seeded issues, {o['decoys']} benign look-alikes.\n",
           "| Hunt | Technique | TP | FP | FN | Draft FP rate | Tuned FP rate | Report grade |", "|---|---|---|---|---|---|---|---|"]
    for r in e["per_hunt"]:
        g = r["grade"]
        out.append(f"| {r['hunt']} {r['title']} | {r['technique']} | {r['tp']} | {r['fp']} | {r['fn']} | "
                   f"{r['draft_fp_rate']} | {r['tuned_fp_rate']} | {g['score']}/{g['of']} |")
    return "\n".join(out) + "\n"


def main() -> int:
    e = evaluate()
    md = to_markdown(e)
    print(md)
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(md)
    return 0 if e["gate_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

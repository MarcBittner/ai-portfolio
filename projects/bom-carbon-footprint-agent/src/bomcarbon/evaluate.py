"""Offline eval: mapping accuracy per class, abstention quality, number-drift detection. Prints a report."""
from __future__ import annotations

import json
import sys

from . import verify
from .cases import HELDOUT, LABELLED
from .factors import BY_ID
from .mapper import map_line

GATE = {"dev_accuracy": 0.95, "heldout_confident_wrong": 0, "drift_detected": 1.0}


def _score(cases: list[tuple[str, str]]) -> dict:
    per: dict[str, list[int]] = {}
    rows, conf_wrong, abst, abst_of_wrong, wrong = [], 0, 0, 0, 0
    for text, gold in cases:
        m = map_line(text)
        ok = m.factor_id == gold
        cat = BY_ID[gold].category
        per.setdefault(cat, [0, 0])
        per[cat][0] += 1
        per[cat][1] += ok
        abst += m.needs_review
        wrong += not ok
        abst_of_wrong += (not ok) and m.needs_review
        conf_wrong += (not ok) and not m.needs_review
        rows.append({"text": text, "gold": gold, "pred": m.factor_id, "confidence": m.confidence,
                     "flagged": m.needs_review, "ok": ok})
    n = len(cases)
    correct = sum(v[1] for v in per.values())
    return {
        "n": n, "accuracy": round(correct / n, 4), "flagged_for_review": abst,
        "wrong": wrong, "wrong_and_flagged": abst_of_wrong, "confident_wrong": conf_wrong,
        "per_class": {k: {"n": v[0], "correct": v[1], "accuracy": round(v[1] / v[0], 4)}
                      for k, v in sorted(per.items())},
        "rows": rows,
    }


def _drift_cases() -> dict:
    ids = {"L01", "L02"}
    allowed = {"total": 25.1, "line L01": 3.4}
    probes = [
        ("Total is 25.1 kg and L01 is 3.4 kg.", False),
        ("Total is 251 kg, a decimal slip.", True),
        ("Total is 41.2 kg across the BOM.", True),
        ("L01 contributes 9 kg.", True),
        ("See L99 for details, total 25.1 kg.", True),
        ("Totals 25.1 kg; L02 is unknown at 3.4 kg.", False),
    ]
    hit = 0
    for text, should_flag in probes:
        r = verify.check_narration(text, ids, allowed, 25.1)
        hit += (not r["ok"]) == should_flag
    return {"probes": len(probes), "correct": hit, "rate": round(hit / len(probes), 4)}


def run() -> dict:
    dev, held, drift = _score(LABELLED), _score(HELDOUT), _drift_cases()
    gate = {
        "dev_accuracy": dev["accuracy"] >= GATE["dev_accuracy"],
        "heldout_confident_wrong": held["confident_wrong"] <= GATE["heldout_confident_wrong"],
        "drift_detected": drift["rate"] >= GATE["drift_detected"],
    }
    return {"dev": dev, "heldout": held, "drift": drift, "gate": gate, "gate_pass": all(gate.values()),
            "note": "dev lines were written alongside the rules; held-out lines were not used to tune them"}


def markdown(r: dict) -> str:
    out = ["# Eval (offline, deterministic)", ""]
    for name in ("dev", "heldout"):
        s = r[name]
        out += [(f"## {name}: {s['n']} lines, accuracy {s['accuracy']:.4f}, flagged {s['flagged_for_review']}, "
                f"wrong {s['wrong']} (flagged {s['wrong_and_flagged']}, confident {s['confident_wrong']})"),
                "",
                "| class | n | correct | accuracy |", "|---|---|---|---|"]
        out += [f"| {k} | {v['n']} | {v['correct']} | {v['accuracy']:.4f} |" for k, v in s["per_class"].items()]
        out.append("")
    d = r["drift"]
    out += [f"## number-drift probes: {d['correct']}/{d['probes']}", "",
            f"gate: {json.dumps(r['gate'])} -> {'PASS' if r['gate_pass'] else 'FAIL'}", ""]
    return "\n".join(out)


if __name__ == "__main__":
    res = run()
    print(markdown(res))
    sys.exit(0 if res["gate_pass"] else 1)

"""Offline eval and regression gate. Every number comes from running the real code paths."""

from . import bpmn, improve, ir
from .scenarios import EXTRA_DEV, SCENARIOS

GATE = {"kind_recall_min": 0.9, "planted_recall_min": 1.0, "control_false_positives_max": 0,
        "lint_pass_min": 1.0, "gain_min_pct": 15.0, "structure_exact_min": 1.0}


def _kind_scores(pairs):
    out = {}
    for k in ir.KINDS:
        tp = sum(1 for g, p in pairs if g == k and p == k)
        fn = sum(1 for g, p in pairs if g == k and p != k)
        fp = sum(1 for g, p in pairs if g != k and p == k)
        out[k] = {"n": tp + fn, "precision": round(tp / (tp + fp), 3) if tp + fp else None,
                  "recall": round(tp / (tp + fn), 3) if tp + fn else None}
    return out


def run(degrade: bool = False) -> dict:
    pairs, lint_ok, lint_total, struct = [], 0, 0, []
    cases = [(k, s["text"], s["gold"]) for k, s in SCENARIOS.items()]
    cases += [(f"dev{i + 1}", e["text"], e["gold"]) for i, e in enumerate(EXTRA_DEV)]
    for key, text, gold in cases:
        proc, steps = ir.parse(text, degrade=degrade)
        pairs += list(zip(gold, [s.kind for s in steps], strict=False))
        struct.append(len(steps) == len(gold))
        for r in bpmn.lint(bpmn.to_xml(proc, key)):
            lint_total += 1
            lint_ok += r["ok"]

    found, planted_total, control_fp, gains = 0, 0, 0, {}
    for key, sc in SCENARIOS.items():
        proc, _ = ir.parse(sc["text"], degrade=degrade)
        _, _, props, before, after, new = improve.full_loop(proc, sc["truth"])
        ids = [(p["kind"], p["task"].lower()) for p in props]
        for want in sc["planted"]:
            planted_total += 1
            kind, kw = want.split(":")
            found += any(k == kind and kw in t for k, t in ids)
        if not sc["planted"]:
            control_fp += len(props)
        gains[key] = improve.gain(before, after)
        for r in bpmn.lint(bpmn.to_xml(new, key)):
            lint_total += 1
            lint_ok += r["ok"]

    scores = _kind_scores(pairs)
    worst = min((v["recall"] for v in scores.values() if v["recall"] is not None), default=0)
    planted_recall = round(found / planted_total, 3) if planted_total else 0
    min_gain = min(g["mean_cycle_pct"] for k, g in gains.items() if SCENARIOS[k]["planted"])
    metrics = {
        "kind_scores": scores, "worst_kind_recall": worst,
        "structure_exact": round(sum(struct) / len(struct), 3),
        "planted_found": found, "planted_total": planted_total, "planted_recall": planted_recall,
        "control_false_positives": control_fp,
        "lint_pass": round(lint_ok / lint_total, 3), "lint_checks": lint_total,
        "gains": gains, "min_gain_pct": min_gain,
    }
    checks = [
        ("every step kind recalled >= %.0f%%" % (100 * GATE["kind_recall_min"]),
         worst >= GATE["kind_recall_min"]),
        ("step counts match the labelled answer", metrics["structure_exact"] >= GATE["structure_exact_min"]),
        ("every planted problem found in the log", planted_recall >= GATE["planted_recall_min"]),
        ("clean control process gets zero proposals", control_fp <= GATE["control_false_positives_max"]),
        ("all generated BPMN passes lint (before and after changes)", metrics["lint_pass"] >= GATE["lint_pass_min"]),
        (f"approved changes cut mean cycle time >= {GATE['gain_min_pct']:.0f}% on problem processes",
         min_gain >= GATE["gain_min_pct"]),
    ]
    return {"degraded": degrade, "metrics": metrics, "gate": GATE,
            "checks": [{"check": c, "ok": bool(o)} for c, o in checks], "passed": all(o for _, o in checks),
            "note": "Development set: the labelled steps were used while writing the rules. "
                    "Gains are simulated replays on a held-out seed."}

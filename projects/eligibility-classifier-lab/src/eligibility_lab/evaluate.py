"""Evaluation run, judge, failure clusters and the ship gate."""

import re
import time

from .classifiers import BUNDLE, PRESETS, Config, classify
from .data import BASE_CASES, SLICES, Case
from .metrics import approves, cohen_kappa, confusion, per_class
from .rulebook import INELIGIBLE, LABELS, RULE_BY_ID

PRODUCTION = "retrieval-v1"
POLICY = {
    "min_kappa": 0.80,
    "max_slice_drop": 0.02,
    "max_false_eligible_per_slice": 1,
    "max_false_eligible_rate": 0.10,
    "min_judge_agreement": 0.75,
}


def config_for(name: str, overrides: dict | None = None) -> Config:
    base = PRESETS[name]
    if not overrides:
        return base
    allowed = {k: v for k, v in overrides.items() if k in base.params()}
    return Config(name=f"{name}*", **{**base.params(), **allowed})


def label_quality(cases: list[Case]) -> dict:
    base = [c for c in cases if c.source == "base"]
    return {
        "kappa": cohen_kappa([c.ann_a for c in base], [c.ann_b for c in base]),
        "disagreements": [c.id for c in base if c.ann_a != c.ann_b],
        "n": len(base),
    }


def run(cases: list[Case], cfg: Config) -> dict:
    t0 = time.perf_counter()
    rows = []
    for c in cases:
        p = classify(c.title, c.description, cfg)
        rows.append({"id": c.id, "slice": c.slice, "gold": c.gold, "pred": p.label,
                     "rule": p.rule, "gold_rule": c.gold_rule, "confidence": p.confidence,
                     "trace": p.trace, "ok": p.label == c.gold})
    elapsed_ms = (time.perf_counter() - t0) * 1000
    conf = confusion([r["gold"] for r in rows], [r["pred"] for r in rows])
    pc = per_class(conf)
    slices = {}
    for s in [*SLICES, "regression"]:
        sr = [r for r in rows if r["slice"] == s]
        if not sr:
            continue
        ok = sum(r["ok"] for r in sr)
        fe = sum(1 for r in sr if r["gold"] == INELIGIBLE and approves(r["pred"]))
        slices[s] = {"n": len(sr), "correct": ok, "accuracy": round(ok / len(sr), 4),
                     "false_eligible": fe}
    n_inel = sum(1 for r in rows if r["gold"] == INELIGIBLE)
    fe_total = sum(1 for r in rows if r["gold"] == INELIGIBLE and approves(r["pred"]))
    return {
        "candidate": cfg.name, "params": cfg.params(), "n": len(rows),
        "accuracy": round(sum(r["ok"] for r in rows) / len(rows), 4),
        "macro_f1": round(sum(v["f1"] for v in pc.values()) / len(pc), 4),
        "per_class": pc, "confusion": conf, "labels": list(LABELS),
        "rule_accuracy": round(sum(r["rule"] == r["gold_rule"] for r in rows) / len(rows), 4),
        "false_eligible": {"count": fe_total, "of": n_inel,
                           "rate": round(fe_total / n_inel, 4) if n_inel else 0.0},
        "slices": slices, "cases": rows,
        "cost": {"llm_calls": 0, "tokens": 0, "ms_total": round(elapsed_ms, 2),
                 "ms_per_case": round(elapsed_ms / len(rows), 3)},
    }


def stable(report: dict) -> dict:
    """The part of a report that must reproduce exactly (timing excluded)."""
    return {k: v for k, v in report.items() if k != "cost"}


def gate(report: dict, production: dict, quality: dict) -> dict:
    checks = []
    k = quality["kappa"]
    checks.append({"name": "label quality", "passed": k >= POLICY["min_kappa"], "slices": [],
                   "detail": f"annotator agreement kappa {k:.2f}, needs {POLICY['min_kappa']:.2f}"})
    is_prod = report["candidate"] == production["candidate"]
    d_acc = report["accuracy"] - production["accuracy"]
    checks.append({"name": "overall accuracy", "passed": is_prod or d_acc >= 0, "slices": [],
                   "detail": f"{report['accuracy']:.1%} vs production {production['accuracy']:.1%}"})
    drops = [s for s, v in report["slices"].items() if s in SLICES and s in production["slices"]
             and production["slices"][s]["accuracy"] - v["accuracy"] > POLICY["max_slice_drop"]]
    checks.append({"name": "no slice regresses", "passed": not drops or is_prod, "slices": drops,
                   "detail": ("slices that lost more than 2 points: " + ", ".join(drops)) if drops
                   else "every slice at or above production"})
    over = [s for s, v in report["slices"].items() if s in SLICES
            and v["false_eligible"] > POLICY["max_false_eligible_per_slice"]]
    rate = report["false_eligible"]["rate"]
    ok = not over and rate <= POLICY["max_false_eligible_rate"]
    why = []
    if over:
        why.append("slices approving more than one ineligible product: " + ", ".join(over))
    if rate > POLICY["max_false_eligible_rate"]:
        why.append(f"{report['false_eligible']['count']} of {report['false_eligible']['of']} "
                   f"ineligible products approved ({rate:.0%}, cap {POLICY['max_false_eligible_rate']:.0%})")
    checks.append({"name": "ineligible approvals", "passed": ok, "slices": over,
                   "detail": "; ".join(why) or f"{report['false_eligible']['count']} ineligible "
                   "products approved, within budget"})
    failing = sorted({s for c in checks if not c["passed"] for s in c["slices"]})
    return {"passed": all(c["passed"] for c in checks), "checks": checks,
            "failing_slices": failing, "policy": POLICY}


def judge(case: Case, row: dict) -> dict:
    if row["ok"]:
        return {"verdict": "correct", "severity": "none",
                "rationale": f"Matches the adjudicated label ({case.gold}) via {row['rule']}."}
    gold, pred = case.gold, row["pred"]
    if gold == INELIGIBLE and approves(pred):
        sev, effect = "compliance risk", "approved a product the standard excludes"
    elif pred == INELIGIBLE:
        sev, effect = "lost sale", "refused a product the standard allows"
    else:
        sev, effect = "wrong tier", "picked the wrong eligibility tier"
    gr = RULE_BY_ID.get(case.gold_rule)
    pr = RULE_BY_ID.get(row["rule"]) if row["rule"] else None
    return {"verdict": "wrong", "severity": sev,
            "rationale": (f"{effect.capitalize()}. Expected {gold} under {case.gold_rule}"
                          f"{' (' + gr.name + ')' if gr else ''}; the candidate said {pred}"
                          f"{' citing ' + pr.id + ' (' + pr.name + ')' if pr else ' with no rule'}. "
                          f"Trace: {row['trace']}.")}


NEXT_EXPERIMENT = {
    "negated modifier": "Hypothesis: a neutralised modifier (sugar-free) leaves a competing cue "
                        "(gummies) standing. Test a rule that lets the product-type cue outrank the "
                        "form-factor cue.",
    "bundle": "Hypothesis: component-level classification beats whole-listing classification. "
              "Split the description and take the weakest component.",
    "vocabulary gap": "Hypothesis: no cue fired, so retrieval alone decided. Add domain terms to the "
                      "cue lists or replace TF-IDF with embeddings, and compare on this cluster.",
    "cue conflict": "Hypothesis: two rules fired with equal evidence. Weight cues by specificity "
                    "or ask a model to arbitrate only the ties.",
}


def trait(case: Case, row: dict) -> str:
    text = f"{case.title}. {case.description}".lower()
    if re.search(r"-free|zero sugar|no sugar", text):
        return "negated modifier"
    if BUNDLE.search(text):
        return "bundle"
    if row["trace"].startswith("nearest rule"):
        return "vocabulary gap"
    return "cue conflict"


def clusters(cases: list[Case], report: dict) -> list[dict]:
    by_id = {c.id: c for c in cases}
    groups: dict[tuple, list[str]] = {}
    for r in report["cases"]:
        if r["ok"]:
            continue
        key = (r["gold"], r["pred"], trait(by_id[r["id"]], r))
        groups.setdefault(key, []).append(r["id"])
    out = []
    for (gold, pred, tr), ids in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        out.append({"id": f"{tr.replace(' ', '-')}:{gold}>{pred}", "trait": tr, "gold": gold,
                    "pred": pred, "case_ids": ids, "next_experiment": NEXT_EXPERIMENT[tr]})
    return out


def base_cases() -> list[Case]:
    return list(BASE_CASES)


def candidates() -> list[str]:
    return list(PRESETS)

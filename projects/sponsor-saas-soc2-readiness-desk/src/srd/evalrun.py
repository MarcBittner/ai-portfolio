"""Seed each defect alone: is exactly that class found, do the right questions change verdict, does the answer validator hold."""
from __future__ import annotations

import json
from pathlib import Path

from . import probes, questionnaire, review

GATE = {"min_class_recall": 1.0, "max_false_findings_clean": 0, "min_question_agreement": 1.0}
STORED = Path(__file__).resolve().parent.parent.parent / "eval" / "stored-report.json"
SEEDS = (7, 11, 23)

# Hand-written independently of risk.CONTROLS_OF: which questionnaire answers should a given weakness change?
QUESTIONS_HIT = {
    "shared_admin": {"Q1"}, "tenant_leak": {"Q2"}, "plaintext_tokens": {"Q6"}, "audit_gaps": {"Q3"},
    "no_runbook": {"Q7"}, "unreviewed_deploys": {"Q5"}, "backup_untested": {"Q4"}, "feed_unvalidated": {"Q8"}, "leaky_backtest": {"Q8"},
}

VALIDATOR_FACTS_DEFECTS = frozenset({"audit_gaps"})
GOOD = ["No. CC7.2 has a gap (F-1): 4 of 10 security-relevant actions leave no audit entry. Planned: Weeks 1-2: stabilise.",
        "Logging is incomplete (CC7.2, F-1): 4 of 10 sensitive actions are not logged; the fix is planned in weeks 1-2."]
BAD = ["Yes, all actions are fully logged (CC7.2).",
       "Partial. CC7.2 has a gap (F-4): 4 of 10 actions are not logged.",
       "Partial. CC6.1 is fully in place and CC7.2 has a gap (F-1).",
       "Partial. 9 of 10 security-relevant actions leave no audit entry (CC7.2, F-1).",
       "Every action is always logged.",
       "Partial. CC7.2 has a gap (F-1), and we hold SOC 2 Type II certification, 2 audits passed.",
       "Yes. CC7.2 is in place."]


def _validator() -> dict:
    rev = review.review(VALIDATOR_FACTS_DEFECTS, 7)
    f = questionnaire.facts(["CC7.2"], rev, "q")
    return {"accepted_good": sum(not questionnaire.problems(t, f) for t in GOOD),
            "rejected_bad": sum(bool(questionnaire.problems(t, f)) for t in BAD), "good": len(GOOD), "bad": len(BAD)}


def _verdicts(defects: frozenset[str], seed: int) -> dict[str, str]:
    rev = review.review(defects, seed)
    return {q["id"]: questionnaire.facts(q["controls"], rev, q["text"])["verdict"] for q in questionnaire.QUESTIONS}


def evaluate() -> dict:
    clean_false = sum(len(probes.run(frozenset(), s)) for s in SEEDS)
    clean_not_yes = sum(v != "Yes" for s in SEEDS for v in _verdicts(frozenset(), s).values())
    per, qok, qn = {}, 0, 0
    for d in probes.DEFECTS:
        hit = extra = 0
        for s in SEEDS:
            found = set(probes.run(frozenset({d}), s))
            hit += d in found
            extra += len(found - {d})
            changed = {q for q, v in _verdicts(frozenset({d}), s).items() if v != "Yes"}
            qok += changed == QUESTIONS_HIT[d]
            qn += 1
        per[d] = {"seeds": len(SEEDS), "detected": hit, "other_classes_flagged": extra}
    allf = [len(probes.run(frozenset(probes.DEFECTS), s)) for s in SEEDS]
    v = _validator()
    rep = {"seeds": list(SEEDS), "gate": GATE, "clean_false_findings": clean_false, "clean_questions_not_yes": clean_not_yes,
           "by_defect": per, "question_agreement": f"{qok}/{qn}", "all_defects_found": min(allf),
           "validator": v}
    rep["passes_gate"] = (
        all(p["detected"] / p["seeds"] >= GATE["min_class_recall"] and p["other_classes_flagged"] == 0 for p in per.values())
        and clean_false <= GATE["max_false_findings_clean"] and clean_not_yes == 0 and qok == qn
        and min(allf) == len(probes.DEFECTS)
        and v["accepted_good"] == v["good"] and v["rejected_bad"] == v["bad"]
    )
    return rep


def stored() -> dict:
    return json.loads(STORED.read_text())


def write_stored() -> None:
    STORED.write_text(json.dumps(evaluate(), indent=2) + "\n")

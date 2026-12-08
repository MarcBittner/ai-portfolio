"""Evidence judge: is a code's supporting sentence a performed, current procedure of the right family?
Deliberately coarse (no tooth or surface counting); its agreement with human labels is measured and gated."""
from __future__ import annotations

import re

from .data import EXPERT_EVIDENCE
from .extract import CUES, HIST, NEG, PLAN, family_of

MIN_ACCURACY = 0.90
MIN_KAPPA = 0.70


def judge(sentence: str, code: str) -> tuple[bool, str]:
    if not re.search(CUES[family_of(code)], sentence, re.I):
        return False, "the sentence does not describe this procedure"
    for pat, why in ((NEG, "declined or deferred"), (PLAN, "planned or recommended, not performed"),
                     (HIST, "historical, not done at this visit")):
        m = pat.search(sentence)
        if m:
            return False, f"mentions the procedure but it is {why} ('{m.group(0).strip()}')"
    return True, "performed at this visit"


def calibration() -> dict:
    rows = []
    for sentence, code, human in EXPERT_EVIDENCE:
        said, why = judge(sentence, code)
        rows.append({"sentence": sentence, "code": code, "human": human, "judge": said, "why": why})
    n = len(rows)
    agree = sum(r["human"] == r["judge"] for r in rows)
    p_h = sum(r["human"] for r in rows) / n
    p_j = sum(r["judge"] for r in rows) / n
    expected = p_h * p_j + (1 - p_h) * (1 - p_j)
    acc = agree / n
    kappa = (acc - expected) / (1 - expected) if expected < 1 else 1.0
    return {"n": n, "agreement": round(acc, 4), "kappa": round(kappa, 4), "min_agreement": MIN_ACCURACY,
            "min_kappa": MIN_KAPPA, "ok": acc >= MIN_ACCURACY and kappa >= MIN_KAPPA,
            "disagreements": [r for r in rows if r["human"] != r["judge"]]}

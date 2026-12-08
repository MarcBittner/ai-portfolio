"""Regression gate: block a candidate when a slice loses defect recall against the
baseline, or when its verdicts stop agreeing with the human reviewers."""

RECALL_TOLERANCE = 0.05
MIN_KAPPA = 0.60


def check_gate(candidate: dict, baseline: dict) -> dict:
    reasons = []
    for sl, m in candidate["slices"].items():
        base = baseline["slices"].get(sl)
        if base and m["defect_recall"] < base["defect_recall"] - RECALL_TOLERANCE:
            reasons.append({
                "rule": "slice_recall", "slice": sl,
                "message": f"{sl}: defect recall {m['defect_recall']:.2f} is below baseline "
                           f"{base['defect_recall']:.2f} by more than {RECALL_TOLERANCE:.2f}."})
    kappa = candidate["overall"]["kappa"]
    if kappa < MIN_KAPPA:
        reasons.append({
            "rule": "agreement", "slice": None,
            "message": f"Agreement with human verdicts (kappa {kappa:.2f}) is below {MIN_KAPPA:.2f}."})
    return {"passed": not reasons, "reasons": reasons, "candidate": candidate["candidate"],
            "baseline": baseline["candidate"], "kappa": kappa,
            "min_kappa": MIN_KAPPA, "recall_tolerance": RECALL_TOLERANCE}

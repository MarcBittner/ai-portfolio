"""Accept or reject a pipeline change by comparing it with the baseline run."""

TOL = {"auc": 0.01, "accuracy": 0.02, "brier": 0.01, "subgroup_accuracy": 0.03, "cohort_share": 0.05}


def compare(base: dict, cand: dict) -> dict:
    reasons, rows = [], []
    for grp in ("all", "under_55", "over_55"):
        b, c = base[grp], cand[grp]
        rows.append({"group": grp, "n": c["n"], "auc": [round(b["auc"], 3), round(c["auc"], 3)],
                     "accuracy": [round(b["accuracy"], 3), round(c["accuracy"], 3)],
                     "brier": [round(b["brier"], 3), round(c["brier"], 3)]})
    b, c = base["all"], cand["all"]
    if b["auc"] - c["auc"] > TOL["auc"]:
        reasons.append(f"AUC fell {b['auc'] - c['auc']:.3f} (limit {TOL['auc']})")
    if b["accuracy"] - c["accuracy"] > TOL["accuracy"]:
        reasons.append(f"accuracy fell {b['accuracy'] - c['accuracy']:.3f} (limit {TOL['accuracy']})")
    if c["brier"] - b["brier"] > TOL["brier"]:
        reasons.append(f"Brier score rose {c['brier'] - b['brier']:.3f} (limit {TOL['brier']})")
    for grp in ("under_55", "over_55"):
        drop = base[grp]["accuracy"] - cand[grp]["accuracy"]
        if drop > TOL["subgroup_accuracy"]:
            reasons.append(f"{grp} accuracy fell {drop:.3f} (limit {TOL['subgroup_accuracy']})")
    share_b = base["over_55"]["n"] / base["all"]["n"]
    share_c = cand["over_55"]["n"] / cand["all"]["n"]
    if share_b - share_c > TOL["cohort_share"]:
        reasons.append(f"patients over 55 fell from {share_b:.0%} to {share_c:.0%} of the test set "
                       f"(limit {TOL['cohort_share']:.0%} points)")
    return {"verdict": "REJECT" if reasons else "ACCEPT", "reasons": reasons, "groups": rows}

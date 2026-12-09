"""Scores the deterministic checks per defect class. Misses are reported, not hidden."""

from scorecard_desk import changes, gate


def rules_eval() -> dict:
    rows = []
    for pr in changes.PRS:
        found = gate.rule_findings(pr["diff"])
        if pr["defect"] == "clean":
            outcome = "false alarm" if found else "passed clean"
        else:
            hit = any(f["rule"] == pr["defect"] and f["line"] == pr["bad_line"] for f in found)
            outcome = "caught" if hit else "missed"
        rows.append({"pr": pr["id"], "defect": pr["defect"], "outcome": outcome})
    defects = [r for r in rows if r["defect"] != "clean"]
    clean = [r for r in rows if r["defect"] == "clean"]
    return {
        "rows": rows,
        "caught": sum(r["outcome"] == "caught" for r in defects),
        "defects": len(defects),
        "false_alarms": sum(r["outcome"] == "false alarm" for r in clean),
        "clean": len(clean),
    }

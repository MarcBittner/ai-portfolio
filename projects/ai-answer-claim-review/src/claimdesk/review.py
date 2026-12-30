import inspect

from claimdesk.data import ANSWERS

LABELS = ("accurate", "wrong", "unsupported")
SEVERITIES = ("minor", "major", "critical")
BY_ID = {a["id"]: a for a in ANSWERS}
CLAIMS = {c["id"]: c for a in ANSWERS for c in a["claims"]}


class Invalid(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


def public(answer):
    return {
        "id": answer["id"],
        "title": answer["title"],
        "question": answer["question"],
        "code": "\n\n".join(inspect.getsource(f).replace("  # noqa: B006", "") for f in answer["code"]),
        "claims": [{"id": c["id"], "text": c["text"], "has_check": c["probe"] is not None} for c in answer["claims"]],
    }


def run_check(claim_id):
    c = CLAIMS.get(claim_id)
    if not c or not c["probe"]:
        raise Invalid("claim_id", "there is no check for this claim")
    return c["probe"]()


def score(answer_id, marks):
    answer = BY_ID.get(answer_id)
    if not answer:
        raise Invalid("answer_id", "unknown answer")
    ids = [c["id"] for c in answer["claims"]]
    if extra := sorted(set(marks) - set(ids)):
        raise Invalid("marks", f"not a claim of this answer: {extra[0]}")
    for i in ids:
        m = marks.get(i)
        if not m or m["label"] not in LABELS:
            raise Invalid(i, "choose accurate, wrong or unsupported")
        if m["label"] != "accurate":
            if m["severity"] not in SEVERITIES:
                raise Invalid(i, "choose how serious it is")
            if len(m["note"].strip()) < 10:
                raise Invalid(i, "say what is wrong or missing (10 characters or more)")

    rows = []
    for c in answer["claims"]:
        m = marks[c["id"]]
        flagged, faulty = m["label"] != "accurate", c["label"] != "accurate"
        if m["label"] == c["label"]:
            outcome = "match"
        elif faulty and not flagged:
            outcome = "missed"
        elif flagged and not faulty:
            outcome = "false alarm"
        else:
            outcome = "other label"
        rows.append({
            "claim_id": c["id"], "claim": c["text"], "outcome": outcome,
            "your_label": m["label"], "your_severity": m["severity"] if flagged else "none",
            "your_note": m["note"].strip(),
            "reference_label": c["label"], "reference_severity": c["severity"],
            "reason": c["why"], "source": c["source"],
        })
    faults = [r for r in rows if r["reference_label"] != "accurate"]
    rank = ("none", *SEVERITIES)
    worst = max((r["your_severity"] for r in rows), key=rank.index)
    return {
        "answer_id": answer_id,
        "question": answer["question"],
        "verdict": {"none": "accept", "minor": "accept with fixes"}.get(worst, "reject"),
        "matched": sum(r["outcome"] == "match" for r in rows),
        "claims": len(rows),
        "faults_found": sum(r["your_label"] != "accurate" for r in faults),
        "faults": len(faults),
        "false_alarms": sum(r["outcome"] == "false alarm" for r in rows),
        "rows": rows,
    }

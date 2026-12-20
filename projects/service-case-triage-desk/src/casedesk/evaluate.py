"""Scores only the rule-based classifier on hand-written cases; the model's suggestions are
validated at request time, not scored here."""
from __future__ import annotations

from casedesk.ai import classify_offline

CASES = [
    ("Invoice shows a duplicate charge, please refund", "billing_question", "Medium"),
    ("Our statement is overcharged for March", "billing_question", "Medium"),
    ("Locked out, password reset not working", "access_problem", "Medium"),
    ("SSO login fails, outage for the whole team", "access_problem", "Urgent"),
    ("Need a copy of the certificate and an export of documents", "document_request", "Medium"),
    ("Any update on the status? When will it finish", "matter_status", "Medium"),
    ("The address is wrong, please correct our record", "data_correction", "Medium"),
    ("Unacceptable, third time this was lost, we will escalate", "complaint", "High"),
    ("Hello there", "other", "Medium"),
    ("Filing deadline today, cannot work, access broken", "access_problem", "Urgent"),
]


def evaluate() -> dict:
    rows, ok_c, ok_p = [], 0, 0
    for text, cat, pri in CASES:
        got = classify_offline(text)
        c, p = got["category"] == cat, got["priority"] == pri
        ok_c, ok_p = ok_c + c, ok_p + p
        rows.append({"text": text, "want": cat, "got": got["category"], "want_priority": pri,
                     "got_priority": got["priority"], "ok": c and p})
    n = len(CASES)
    return {"n": n, "category_accuracy": round(ok_c / n, 2), "priority_accuracy": round(ok_p / n, 2), "rows": rows}


if __name__ == "__main__":
    r = evaluate()
    print(f"category {r['category_accuracy']}  priority {r['priority_accuracy']}  n={r['n']}")
    raise SystemExit(0 if r["category_accuracy"] >= 0.9 and r["priority_accuracy"] >= 0.9 else 1)

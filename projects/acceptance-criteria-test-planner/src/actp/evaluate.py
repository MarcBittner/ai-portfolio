"""Labelled release scopes: criteria review, scores, priority order, budget allocation and questions.

The scopes and expected values are written by hand, independently of the rules. This checks the rules on known
phrasings; it does not claim coverage of real release scopes.
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import plan
from .samples import SAMPLES

EXTRA_SCOPES = {
    "search": """Release: Search relevance fix
Budget hours: 3
---
Story: Empty result page copy
Impact: low
Risk: low
Scope: fix
Criteria:
- An empty search result shows the suggestion links
- The page should be fast
""",
    "roles": """Release: Access role editor
Budget hours: 4
---
Story: Restricted role assignment
Impact: high
Risk: medium
Scope: change
Criteria:
- Only an owner can assign the admin role
- A non-owner is denied with a 403
- Assigning a role is written to the audit log exactly once
""",
}

CASES = [
    {"id": "billing", "source": "sample", "budget": None,
     "expect": {
         "S1": {"impact": "high", "risk": "high", "scope": "new", "criteria_count": 3, "state": "complete", "gaps": [], "score": 46, "hours": 2.5},
         "S2": {"impact": "medium", "risk": "low", "scope": "change", "criteria_count": 2, "state": "partial",
                "gaps": ["edge cases"], "score": 20, "hours": 1.75},
         "S3": {"impact": "low", "risk": "medium", "scope": "change", "criteria_count": 2, "state": "partial",
                "gaps": ["edge cases", "negative path"], "score": 20, "hours": 1.75},
         "S4": {"impact": "high", "risk": "high", "scope": "change", "criteria_count": 2, "state": "vague",
                "gaps": ["edge cases", "negative path", "permission check", "data validation"], "score": 44, "hours": 2.5},
         "S5": {"impact": "low", "risk": "low", "scope": "fix", "criteria_count": 1, "state": "partial",
                "gaps": ["negative path"], "score": 10, "hours": 1.25},
         "S6": {"impact": "low", "risk": "low", "scope": "fix", "criteria_count": 0, "state": "missing",
                "gaps": ["happy path", "edge cases", "negative path", "data validation"], "score": 10, "hours": 1.5},
     },
     "rank": ["S1", "S4", "S2", "S3", "S5", "S6"],
     "covered": ["S1", "S4", "S2", "S5"], "deferred": ["S3", "S6"]},
    {"id": "affiliate", "source": "sample", "budget": None,
     "expect": {
         "S1": {"impact": "high", "risk": "high", "scope": "new", "criteria_count": 3, "state": "complete", "gaps": [], "score": 46, "hours": 2.5},
         "S2": {"impact": "high", "risk": "medium", "scope": "change", "criteria_count": 2, "state": "partial",
                "gaps": ["negative path"], "score": 36, "hours": 1.75},
         "S3": {"impact": "medium", "risk": "medium", "scope": "new", "criteria_count": 2, "state": "vague",
                "gaps": ["negative path"], "score": 30, "hours": 2.0},
         "S4": {"impact": "low", "risk": "low", "scope": "change", "criteria_count": 1, "state": "partial",
                "gaps": ["edge cases", "negative path"], "score": 12, "hours": 1.25},
         "S5": {"impact": "high", "risk": "high", "scope": "change", "criteria_count": 0, "state": "missing",
                "gaps": ["happy path", "edge cases", "negative path"], "score": 44, "hours": 2.0},
     },
     "rank": ["S1", "S5", "S2", "S3", "S4"],
     "covered": ["S1", "S5", "S2", "S3", "S4"], "deferred": []},
    {"id": "contact_center", "source": "sample", "budget": None,
     "expect": {
         "S1": {"impact": "high", "risk": "high", "scope": "new", "criteria_count": 3, "state": "complete", "gaps": [], "score": 46, "hours": 2.5},
         "S2": {"impact": "high", "risk": "high", "scope": "new", "criteria_count": 1, "state": "partial",
                "gaps": ["edge cases", "negative path"], "score": 46, "hours": 1.75},
         "S3": {"impact": "medium", "risk": "medium", "scope": "change", "criteria_count": 2, "state": "vague",
                "gaps": ["edge cases", "negative path"], "score": 28, "hours": 2.0},
         "S4": {"impact": "medium", "risk": "high", "scope": "new", "criteria_count": 2, "state": "partial",
                "gaps": ["edge cases"], "score": 38, "hours": 2.25},
         "S5": {"impact": "low", "risk": "low", "scope": "fix", "criteria_count": 0, "state": "missing",
                "gaps": ["happy path", "edge cases", "negative path"], "score": 10, "hours": 1.5},
     },
     "rank": ["S1", "S2", "S4", "S3", "S5"],
     "covered": ["S1", "S2", "S4"], "deferred": ["S3", "S5"]},
    {"id": "search", "source": "extra", "budget": None,
     "expect": {
         "S1": {"impact": "low", "risk": "low", "scope": "fix", "criteria_count": 2, "state": "vague",
                "gaps": ["negative path"], "score": 10, "hours": 2.0},
     },
     "rank": ["S1"], "covered": ["S1"], "deferred": []},
    {"id": "roles", "source": "extra", "budget": None,
     "expect": {
         "S1": {"impact": "high", "risk": "medium", "scope": "change", "criteria_count": 3, "state": "complete",
                "gaps": [], "score": 36, "hours": 2.0},
     },
     "rank": ["S1"], "covered": ["S1"], "deferred": []},
]
TIGHT_CASES = {"billing": {"budget": 4, "covered": ["S1", "S5"], "deferred": ["S4", "S2", "S3", "S6"]}}


def _text(case: dict) -> str:
    if case["source"] == "sample":
        return next(s["text"] for s in SAMPLES if s["id"] == case["id"])
    return EXTRA_SCOPES[case["id"]]


def field_checks() -> tuple[list[dict], int, int]:
    out: list[dict] = []
    bad = total = 0
    for case in CASES:
        p = plan.build_plan(_text(case), case["budget"])
        got = {s["sid"]: s for s in p["stories"]}
        for sid, exp in case["expect"].items():
            s = got.get(sid)
            for key, want in exp.items():
                actual = {"impact": s["impact"], "risk": s["risk"], "scope": s["scope"],
                          "criteria_count": s["criteria_count"], "state": s["criteria_state"],
                          "gaps": sorted(s["gaps"]), "score": s["score"], "hours": s["hours_needed"]}[key] if s else None
                if key == "gaps" and actual is not None:
                    want = sorted(want)
                ok = actual == want
                total += 1
                bad += not ok
                if not ok:
                    out.append({"case": case["id"], "sid": sid, "field": key, "expected": want, "got": actual})
        if p["rank_order"] != case["rank"]:
            total += 1
            bad += 1
            out.append({"case": case["id"], "sid": "-", "field": "rank_order", "expected": case["rank"], "got": p["rank_order"]})
        if p["covered"] != case["covered"] or p["deferred"] != case["deferred"]:
            total += 1
            bad += 1
            out.append({"case": case["id"], "sid": "-", "field": "allocation", "expected": [case["covered"], case["deferred"]],
                        "got": [p["covered"], p["deferred"]]})
    return out, total - bad, total


def tight_checks() -> tuple[list[dict], int, int]:
    out: list[dict] = []
    ok = total = 0
    for cid, exp in TIGHT_CASES.items():
        text = _text(next(c for c in CASES if c["id"] == cid))
        p = plan.build_plan(text, exp["budget"])
        total += 1
        if p["covered"] == exp["covered"] and p["deferred"] == exp["deferred"]:
            ok += 1
        else:
            out.append({"case": cid, "field": "allocation", "expected": [exp["covered"], exp["deferred"]],
                        "got": [p["covered"], p["deferred"]]})
        total += 1
        if p["extra_hours_for_full_coverage"] > 0 and any("deferred" in t for t in p["tradeoffs"]):
            ok += 1
        else:
            out.append({"case": cid, "field": "tradeoff_visibility", "expected": "deferred tradeoff stated", "got": p["tradeoffs"]})
    return out, ok, total


def question_checks() -> tuple[list[dict], int, int]:
    texts = {c["id"]: _text(c) for c in CASES}
    plans = {cid: plan.build_plan(t, None) for cid, t in texts.items()}
    out: list[dict] = []

    def check(case: str, sid: str, desc: str, fn) -> None:
        qs = next(r["questions"] for r in plans[case]["stories"] if r["sid"] == sid)
        passed = bool(fn(qs))
        out.append({"case": case, "story": sid, "check": desc, "ok": passed})

    check("billing", "S1", "complete story has no clarification questions", lambda qs: qs == [])
    check("billing", "S4", "vague criterion earns a Product measurable-threshold question",
          lambda qs: any(q["owner"] == "Product" and "measurable" in q["question"].lower() for q in qs))
    check("billing", "S4", "permission gap earns a Product question",
          lambda qs: any(q["owner"] == "Product" and "without permission" in q["question"].lower() for q in qs))
    check("billing", "S4", "data gap earns an Engineering question",
          lambda qs: any(q["owner"] == "Engineering" and "exactly-once" in q["question"].lower() for q in qs))
    check("billing", "S6", "missing criteria earn both Product and Engineering questions",
          lambda qs: {q["owner"] for q in qs} == {"Product", "Engineering"})
    check("affiliate", "S2", "missing negative path earns an Engineering question",
          lambda qs: any(q["owner"] == "Engineering" and "invalid input" in q["question"].lower() for q in qs))
    check("affiliate", "S3", "vague criterion earns a Product measurable-threshold question",
          lambda qs: any(q["owner"] == "Product" and "measurable" in q["question"].lower() for q in qs))
    check("affiliate", "S5", "missing criteria earn both Product and Engineering questions",
          lambda qs: {q["owner"] for q in qs} == {"Product", "Engineering"})
    check("contact_center", "S1", "complete story has no clarification questions", lambda qs: qs == [])
    check("contact_center", "S4", "edge gap earns a Product edge-case question",
          lambda qs: any(q["owner"] == "Product" and "boundary" in q["question"].lower() for q in qs))
    passes = sum(1 for x in out if x["ok"])
    return out, passes, len(out)


def run() -> dict:
    fields, field_ok, field_total = field_checks()
    tight, tight_ok, tight_total = tight_checks()
    questions, q_ok, q_total = question_checks()
    gate = field_ok == field_total and tight_ok == tight_total and q_ok == q_total
    return {"field_checks": {"ok": field_ok, "total": field_total, "misses": fields},
            "tight_checks": {"ok": tight_ok, "total": tight_total, "misses": tight},
            "question_checks": {"ok": q_ok, "total": q_total, "rows": questions},
            "cases": len(CASES), "gate_pass": gate}


def main() -> int:
    r = run()
    fc, tc, qc = r["field_checks"], r["tight_checks"], r["question_checks"]
    lines = ["# Eval report", "", f"{r['cases']} hand-labelled release scopes reviewed by the deterministic rules.", "",
             f"- Story field and classification checks: {fc['ok']}/{fc['total']}", f"- Budget allocation and tradeoff checks: {tc['ok']}/{tc['total']}",
             f"- Clarification question checks: {qc['ok']}/{qc['total']}", f"- Gate: {'PASS' if r['gate_pass'] else 'FAIL'}", ""]
    if fc["misses"]:
        lines += ["## Field misses", ""] + [
            f"- {m['case']} {m['sid']} {m['field']}: expected {m['expected']!r}, got {m['got']!r}" for m in fc["misses"]] + [""]
    if tc["misses"]:
        lines += ["## Allocation misses", ""] + [
            f"- {m['case']} {m['field']}: expected {m['expected']!r}, got {m['got']!r}" for m in tc["misses"]] + [""]
    lines += ["## Question checks", "", "| case | story | check | ok |", "|---|---|---|---|"] + [
        f"| {x['case']} | {x['story']} | {x['check']} | {'yes' if x['ok'] else 'no'} |" for x in qc["rows"]]
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:7]))
    return 0 if r["gate_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

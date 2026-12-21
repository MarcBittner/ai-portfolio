"""Ranks candidate automation work by what the measured model would actually deliver, so the ranking moves when the
experiment does."""

from __future__ import annotations

DEFAULTS = [
    {
        "id": "intake-triage",
        "name": "Triage incoming loan-file documents",
        "team": "Operations",
        "docs_per_month": 42000,
        "minutes_per_doc": 1.5,
        "target_accuracy": 0.97,
        "effort": 1,
        "needs": "document type only",
    },
    {
        "id": "checklist-complete",
        "name": "Flag missing documents before underwriting",
        "team": "Underwriting",
        "docs_per_month": 18000,
        "minutes_per_doc": 3.0,
        "target_accuracy": 0.98,
        "effort": 2,
        "needs": "document type plus completeness rules",
    },
    {
        "id": "income-verify",
        "name": "Route income documents to verification",
        "team": "Product",
        "docs_per_month": 9000,
        "minutes_per_doc": 4.0,
        "target_accuracy": 0.99,
        "effort": 2,
        "needs": "type plus field extraction",
    },
    {
        "id": "title-exceptions",
        "name": "Pre-sort title exceptions for counsel",
        "team": "Legal ops",
        "docs_per_month": 2500,
        "minutes_per_doc": 9.0,
        "target_accuracy": 0.995,
        "effort": 3,
        "needs": "long-document reasoning",
    },
]
REVIEW_MINUTES = 0.4


def rank(curve: list[dict], items: list[dict] | None = None) -> list[dict]:
    out = []
    for it in items or DEFAULTS:
        pt = max(
            (c for c in curve if c["accuracy"] >= it["target_accuracy"]), key=lambda c: c["coverage"], default=None
        )
        cov = pt["coverage"] if pt else 0.0
        saved = it["docs_per_month"] * (cov * it["minutes_per_doc"] - (1 - cov) * REVIEW_MINUTES) / 60
        out.append(
            {
                **it,
                "coverage": round(cov, 3),
                "threshold": pt["threshold"] if pt else None,
                "hours_saved_per_month": round(saved),
                "score": round(saved / it["effort"], 1),
                "success_criterion": (
                    f">= {it['target_accuracy']:.1%} accuracy on auto-accepted documents, "
                    f"measured {cov:.0%} auto-accepted"
                    if pt
                    else f"cannot reach {it['target_accuracy']:.1%} with this model: needs a different approach"
                ),
            }
        )
    return sorted(out, key=lambda r: -r["score"])

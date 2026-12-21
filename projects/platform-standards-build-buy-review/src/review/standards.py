from __future__ import annotations

from pydantic import BaseModel, Field

STANDARDS = (
    ("authn", "Sign-in through the shared identity provider"),
    ("timeouts", "Every outbound call has a timeout and a retry budget"),
    ("idempotency", "Write endpoints accept an idempotency key"),
    ("structured_logs", "Structured logs with a correlation id, no personal data"),
    ("data_class", "Data stores carry a classification and retention tag"),
    ("slo", "A published SLO and an error budget"),
)

SERVICES = {
    "medication-orders": {"product_line": "Clinical", "checks": ["authn", "timeouts", "idempotency", "structured_logs", "data_class", "slo"]},
    "supply-catalog": {"product_line": "Procurement", "checks": ["authn", "timeouts", "structured_logs", "data_class"]},
    "family-portal": {"product_line": "Engagement", "checks": ["timeouts", "structured_logs"]},
    "invoice-sync": {"product_line": "Procurement", "checks": ["authn", "idempotency", "slo"]},
}


class Service(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    product_line: str = Field(min_length=1, max_length=40)
    checks: list[str]


class Fleet(BaseModel):
    services: list[Service] = Field(min_length=1, max_length=40)


def conformance(f: Fleet) -> dict:
    ids = [i for i, _ in STANDARDS]
    labels = dict(STANDARDS)
    rows, gaps = [], {i: [] for i in ids}
    for s in f.services:
        have = set(s.checks) & set(ids)
        missing = [i for i in ids if i not in have]
        for i in missing:
            gaps[i].append(s.name)
        rows.append({"name": s.name, "product_line": s.product_line, "score": f"{len(have)}/{len(ids)}", "pct": round(100 * len(have) / len(ids)), "missing": missing})
    shared = sorted(({"id": i, "text": labels[i], "services": v} for i, v in gaps.items() if len(v) * 2 >= len(f.services)), key=lambda x: -len(x["services"]))
    lines: dict[str, list[int]] = {}
    for r in rows:
        lines.setdefault(r["product_line"], []).append(r["pct"])
    return {
        "services": sorted(rows, key=lambda r: r["pct"]),
        "by_product_line": {k: round(sum(v) / len(v)) for k, v in sorted(lines.items())},
        "shared_gaps": shared,
        "advice": [f"Fix once as a shared platform capability, not per team: {g['text']} (missing in {len(g['services'])} of {len(f.services)} services)." for g in shared],
    }

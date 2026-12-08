from __future__ import annotations

import math

from . import harness, llm, profile, sizing

WORKAROUNDS = {
    "versioning": "Write immutable keys with a timestamp or content hash and keep a manifest; rollback = point the manifest at an older key.",
    "object_lock": "No equivalent. Keep backups on a separate account with delete credentials withheld until the product feature exists.",
    "lifecycle": "Run an expiry job from a listing on a schedule; track the request cost of the listing.",
    "kms_encryption": "Encrypt client-side with the customer's key before upload, or use the product's own key management if it satisfies the policy.",
    "replication": "Dual-write from the application or schedule a copy job with ETag verification.",
    "event_notifications": "Poll a listing with start-after on a short interval.",
}


def analyze(text: str, visitor: str = "", use_model: bool = True) -> dict:
    base = profile.extract(text)
    notes: list[dict] = []
    model = {"tier": "offline", "label": "model not used", "ran": False}
    if use_model:
        proposal, reply = llm.propose(text, visitor)
        model = {"tier": reply.tier, "label": reply.label, "ran": reply.ok}
        base, notes = profile.merge_model(base, proposal, text)
    return {"profile": base.as_dict(), "sizing": sizing.size(base), "criteria": [
        {"id": i, "text": harness.CRITERIA[i][0], "needed_because": base.evidence.get(i, "every workload")} for i in harness.plan_for(base)],
        "model": model, "model_notes": notes}


def verdict(rows: list[dict]) -> dict:
    gaps = [r for r in rows if r["kind"] == "product_gap"]
    other = [r for r in rows if r["status"] == "fail" and r["kind"] != "product_gap"]
    if not gaps and not other:
        v = "ready"
    elif other:
        v = "fix_and_rerun"
    else:
        v = "blocked_on_product"
    return {"verdict": v, "passed": sum(r["status"] == "pass" for r in rows), "total": len(rows), "product_gaps": [r["id"] for r in gaps],
            "other_failures": [r["id"] for r in other]}


def facts(prof: dict, rows: list[dict]) -> dict:
    v = verdict(rows)
    return {"verdict": v["verdict"], "passed": v["passed"], "total": v["total"], "pattern": prof["pattern"].replace("_", " "),
            "capacity_tb": math.floor(prof["capacity_tb"]), "gaps": [g.replace("_", " ") for g in v["product_gaps"]],
            "other_failures": len(v["other_failures"])}


def validate(endpoint: str, prof: profile.Profile) -> dict:
    rows = harness.run(endpoint, prof)
    ev = harness.evidence_records(rows, prof)
    for e, r in zip(ev, [r for r in rows if r["kind"] == "product_gap"], strict=True):
        e["workaround"] = WORKAROUNDS.get(r["id"], "")
    return {"rows": rows, "verdict": verdict(rows), "evidence": ev}

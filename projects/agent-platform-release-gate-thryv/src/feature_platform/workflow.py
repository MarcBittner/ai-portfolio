"""Data pipeline and the triage agent workflow that consumes it. Code owns every decision; the prompt version only labels."""
from __future__ import annotations

import re

from .data import ALLOWED_SOURCES, OWNERS, RAW, TENANTS

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b")
MAX_LEN = 500
COMPLETION_FLOOR = 0.75


def run_pipeline(raw: list[tuple] | None = None) -> dict:
    """Stages with a contract each: schema, source allow-list, tenant access, dedupe, PII masking."""
    src = RAW if raw is None else raw
    rows, rejected, seen, masked = [], [], set(), 0
    for rid, tenant, source, text, gold in src:
        reason = None
        if not text.strip() or len(text) > MAX_LEN:
            reason = "schema: text empty or over 500 characters"
        elif source not in ALLOWED_SOURCES:
            reason = f"governance: source '{source}' is not on the allow-list"
        elif tenant not in TENANTS:
            reason = f"access: tenant '{tenant}' has no data agreement"
        elif rid in seen:
            reason = "dedupe: record id already loaded"
        if reason:
            rejected.append({"id": rid, "tenant": tenant, "reason": reason})
            continue
        seen.add(rid)
        clean = PHONE.sub("[phone]", EMAIL.sub("[email]", text))
        masked += clean != text
        rows.append({"id": rid, "tenant": tenant, "source": source, "text": clean, "gold": gold})
    return {"loaded": len(src), "clean": rows, "rejected": rejected, "pii_masked": masked,
            "stages": ["schema", "source allow-list", "tenant access", "dedupe", "PII mask"]}


def triage(platform, label_for_version) -> dict:
    """One agent run over the clean rows: label with each tenant's effective prompt, route to an owner, draft a digest."""
    pipe = run_pipeline()
    trace = [{"step": "pipeline", "detail": f"{len(pipe['clean'])} of {pipe['loaded']} records passed; {len(pipe['rejected'])} rejected; {pipe['pii_masked']} masked"}]
    routed, scored, correct = [], 0, 0
    for r in pipe["clean"]:
        version = platform.effective_version(r["tenant"])
        label = label_for_version(version, r["text"])
        routed.append({"id": r["id"], "tenant": r["tenant"], "version": version, "theme": label, "owner": OWNERS[label], "text": r["text"]})
        if r["gold"]:
            scored += 1
            correct += label == r["gold"]
    trace.append({"step": "classify", "detail": f"{len(routed)} rows labelled with each tenant's prompt version"})
    by_owner: dict[str, int] = {}
    for x in routed:
        if x["owner"] != "no action":
            by_owner[x["owner"]] = by_owner.get(x["owner"], 0) + 1
    trace.append({"step": "route", "detail": f"{sum(by_owner.values())} routed to owners, {len(routed) - sum(by_owner.values())} closed as no action"})
    trace.append({"step": "digest", "detail": "; ".join(f"{o}: {n}" for o, n in sorted(by_owner.items())) or "nothing to route"})
    return {"pipeline": {k: v for k, v in pipe.items() if k != "clean"}, "routed": routed, "trace": trace, "by_owner": by_owner,
            "scored": scored, "correct": correct, "completion": round(correct / scored, 4) if scored else 0.0}

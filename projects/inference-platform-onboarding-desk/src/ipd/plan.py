from __future__ import annotations

from dataclasses import asdict

from . import llm, manifests, nodes, signals


def review(raw: dict, visitor: str = "", use_model: bool = True) -> dict:
    app = signals.Application(**raw)
    extra, model = None, {"ran": False, "tier": "offline", "label": "model not used: rule-based result", "category": "", "quote": ""}
    if use_model:
        d, r = llm.classify(app.use_case, visitor)
        model.update(ran=r.ok, tier=r.tier, label=r.label)
        if d:
            model.update(category=d["category"], quote=str(d.get("quote", "")))
            extra = signals.model_signal(app, d["category"], str(d.get("quote", "")))
            if not extra and d["category"] in ("crypto_mining", "resale"):
                model["label"] += ": its quote was not found in the text or the rules already flagged it, so it adds nothing"
    rv = signals.review(app, extra)
    q = signals.quota(rv.decision, app.gpus_requested)
    tid = signals.tenant_id(app.company)
    return {"tenant": tid, "score": rv.score, "decision": rv.decision, "reasons": rv.reasons,
            "signals": [asdict(s) for s in rv.signals], "quota": q, "manifest": manifests.tenant_manifests(tid, q, rv.decision),
            "model": model, "thresholds": {"hold": signals.HOLD_AT, "reject": signals.REJECT_AT}}


def review_facts(result: dict) -> dict:
    return {"decision": result["decision"], "score": result["score"], "signals": [s["name"] for s in result["signals"]],
            "gpus": result["quota"]["gpus"], "spend_cap_usd": result["quota"]["spend_cap_usd"]}


def node_facts(result: dict) -> dict:
    return {"verdict": result["verdict"], "blockers": result["blockers"], "passed": sum(c["ok"] for c in result["checks"]),
            "total": len(result["checks"]), "gpu_count": int(nodes._num(result["report"].get("gpu_count", 0)))}

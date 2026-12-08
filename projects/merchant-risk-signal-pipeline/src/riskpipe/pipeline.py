"""One merchant through the workflow: five sources in parallel, page reading after the fetch, scoring, a trace on the way."""

from __future__ import annotations

from . import extract
from .data import CATEGORIES, MERCHANTS
from .reliability import Breaker, call
from .scoring import score

SOURCES = ["web_fetch", "domain", "registry", "sanctions", "reputation"]
BUDGET_MS = 30000
REAL_NOTE = "Vendor calls are simulated on a virtual clock; the model call, when used, is timed for real."


def run(merchant_id: str, scenario: str = "normal", use_model: bool = False, breaker: Breaker | None = None, visitor: str = "") -> dict:
    m = MERCHANTS[merchant_id]
    breaker = breaker or Breaker()
    spans = [call(s, scenario, 0, breaker) for s in SOURCES]
    by = {s["source"]: s for s in spans}
    missing = {s["source"] for s in spans if not s["ok"]}
    sig = {"name": m["name"], "declared": m["declared"], "domain_age_days": m["domain_age_days"], "refund": m["refund"], "contact": m["contact"],
           "registry": m["registry"], "sanctions_hit": m["sanctions_hit"], "complaint_rate": m["complaint_rate"]}
    ai = None
    if "web_fetch" not in missing:
        t0 = by["web_fetch"]["end_ms"]
        ai = extract.read_page(m["page"], use_model, visitor)
        ai["injection"] = bool(extract.INJECTION.search(m["page"]))
        dur = ai["model_ms"] or 3
        ai_span = {"source": "ai_read", "start_ms": t0, "end_ms": t0 + dur, "ok": True, "breaker": "n/a", "error": "",
                   "attempts": [{"n": 1, "result": ai["source"], "ms": dur, "wait_ms": 0}], "real": bool(ai["model_ms"])}
        spans.append(ai_span)
        sig["ai"] = {"category": ai["category"], "injection": ai["injection"]}
    verdict = score(sig, missing)
    end = max(s["end_ms"] for s in spans)
    return {
        "merchant": {"id": merchant_id, "name": m["name"], "domain": m["domain"], "declared": CATEGORIES[m["declared"]][0]},
        "scenario": scenario, "spans": spans, "missing": sorted(missing), "verdict": verdict,
        "ai": ai and {**ai, "category_label": CATEGORIES.get(ai["category"], ("Unclear",))[0]},
        "total_ms": end, "budget_ms": BUDGET_MS, "within_budget": end <= BUDGET_MS, "note": REAL_NOTE,
    }


def run_batch(scenario: str, use_model: bool = False, visitor: str = "") -> dict:
    """All merchants one after another with one shared breaker, as a worker draining a queue would."""
    breaker = Breaker()
    results = [run(mid, scenario, use_model, breaker, visitor) for mid in MERCHANTS]
    skipped = sum(1 for r in results for s in r["spans"] if s["breaker"] == "open")
    return {"scenario": scenario, "results": results, "calls_skipped_by_breaker": skipped, "breaker": dict(breaker.failures)}

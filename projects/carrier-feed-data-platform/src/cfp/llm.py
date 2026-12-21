"""Assisted ingestion. `Assistant` is the seam for a Claude-on-Bedrock call; this build ships a deterministic stand-in so the demo needs no cloud account."""

from __future__ import annotations

KINDS = {
    "eligibility": {"member", "mbr", "dob", "birth", "eff", "term", "plan", "enrollee", "subscriber", "fname", "lname"},
    "claims": {"claim", "clm", "cpt", "procedure", "billed", "paid", "dos", "service", "disposition", "amt"},
}


class Assistant:
    name = "deterministic stand-in (swap for Claude on Bedrock via the same two methods)"

    def classify(self, filename: str, content: str) -> dict:
        header = content.splitlines()[0].lower()
        words = {w for w in header.replace("|", " ").replace(",", " ").replace(";", " ").replace("_", " ").split()}
        scores = {k: sum(1 for w in words for t in terms if t in w) for k, terms in KINDS.items()}
        best = max(scores, key=lambda k: scores[k])
        total = sum(scores.values()) or 1
        conf = round(scores[best] / total, 2) if scores[best] else 0.0
        return {"kind": best if conf >= 0.6 else "unknown", "confidence": conf, "evidence": [w for w in words if any(t in w for t in KINDS[best])], "needs_review": conf < 0.8, "assistant": self.name}

    def summarize_failure(self, feed: str, run: dict) -> str:
        err = run["failure"]
        if err["code"] == "header_mismatch":
            return f"{feed}: the file header no longer matches the contract. Missing {', '.join(err['detail']['missing'])}; new columns {', '.join(err['detail']['unexpected']) or 'none'}. Likely a carrier rename: confirm with the carrier, then update the column map in the feed config rather than the code."
        if err["code"] == "bad_rate":
            d = err["detail"]
            top = ", ".join(f"{r} ({n})" for r, n in d["top_reasons"])
            return f"{feed}: {d['bad']} of {d['rows']} rows ({d['bad_rate']:.0%}) broke the contract, above the {d['threshold']:.0%} limit. Main causes: {top}. The load was held back; ask the carrier for a corrected file."
        if err["code"] == "model_test":
            return f"{feed}: loaded, but model test {err['detail']['test']} on {err['detail']['model']}.{err['detail']['column']} failed for {err['detail']['failures']} rows. Rows are in the warehouse; downstream marts should not publish until it is resolved."
        return f"{feed}: {err['code']}"

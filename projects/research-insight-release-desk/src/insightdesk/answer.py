"""One run of the feature: retrieve, call the model (or replay a recording), guard, and time each step."""
import json
import time
from pathlib import Path

from . import checks, llm
from .record import key
from .retrieval import search

RECORDINGS: dict = json.loads(Path(__file__).with_name("recordings.json").read_text())
# Assumed list price per million tokens, so cost can be compared; the demo's own model is free.
PRICE_IN, PRICE_OUT = 0.15, 0.60
NO_GUARDS = {"cite": False, "planted": False, "pii": False, "backstop": False}
ALL_GUARDS = {"cite": True, "planted": True, "pii": True, "backstop": False}


def tokens(text: str) -> int:
    return max(1, len(text) // 4)


def quote_fallback(hits: list[dict]) -> str:
    return " ".join(checks.quote(h["text"], h["id"]) for h in hits[:2]) or checks.ABSTAIN


def run(question: str, retrieval: str, prompt: str, guards: dict, case_id: str = "", live: bool = False,
        visitor: str = "") -> dict:
    spans, start = [], time.perf_counter()

    def span(name: str, since: float, detail: str, ms: float | None = None) -> None:
        spans.append({"name": name, "ms": round(ms if ms is not None else (time.perf_counter() - since) * 1000, 1),
                      "detail": detail})

    hits = search(question, retrieval)
    span("retrieve", start, f"{retrieval}: {', '.join(h['id'] for h in hits) or 'nothing'}")
    msgs = llm.messages(prompt, question, hits)
    t = time.perf_counter()
    rec = RECORDINGS.get(key(case_id, retrieval, prompt)) if case_id and not live else None
    status, model_ms, error = "ok", None, ""
    if rec:
        raw, model, source, model_ms = rec["text"], rec["model"], "recorded", rec["ms"]
    else:
        try:
            got = llm.gateway(msgs, visitor=visitor)
            raw, model, source = got["text"], got["label"], "live"
        except RuntimeError as e:
            raw, model, source, status, error = quote_fallback(hits), "no model", "fallback", "error", str(e)
    span("model", t, f"{model}, {source}" + (f": {error}" if error else ""), model_ms)
    t = time.perf_counter()
    by_id = {h["id"]: h["text"] for h in hits}
    answer, notes = checks.guard(raw, by_id, guards, [h["id"] for h in hits if h["score"] >= checks.STRONG])
    span("guards", t, "; ".join(notes) or "nothing removed")
    tin, tout = tokens(msgs[0]["content"] + msgs[1]["content"]), tokens(raw)
    return {"question": question, "retrieval": retrieval, "prompt": prompt, "answer": answer, "raw": raw,
            "hits": hits, "notes": notes, "model": model, "source": source, "status": status, "spans": spans,
            "latency_ms": round(sum(s["ms"] for s in spans)), "tokens_in": tin, "tokens_out": tout,
            "cost_usd": round((tin * PRICE_IN + tout * PRICE_OUT) / 1e6, 7)}

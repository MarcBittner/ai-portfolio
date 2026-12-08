"""RFQ text -> rows -> quote. The model is asked two narrow things; code verifies both answers."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from . import llm, quote, store, verify
from .catalog import BY_ID
from .matcher import match_line

MAX_LINES = 12
MAX_LLM_ROWS = 2

_PICK_SYS = ("You resolve ambiguous fastener RFQ lines. For each line id, reply on one line: the line id, a colon, "
             "exactly one SKU id copied from that line's candidates, a spaced dash, and a reason of at most 8 words.")
_NOTE_SYS = "Write a two-sentence cover note for a customer quote. Use only the numbers given. No greeting."
_BAD_PICK = "HHCS-M8x1.25-45-8.8-ZN - closest to the line, looks right."


def _suggest_all(rows: list[dict], visitor: str, simulate_bad: bool) -> dict[str, dict]:
    """One model call for all ambiguous lines; each answer is checked against that line's own candidates."""
    if simulate_bad:
        text, tier, label = "\n".join(f"{r['id']}: {_BAD_PICK}" for r in rows), "simulated", "Deliberately wrong model output, injected to show verification."
    else:
        blocks = [f"{r['id']}: {r['text']}\n" + "\n".join(f"  - {c['id']}" for c in r["candidates"][:4]) for r in rows]
        try:
            res = llm.chat(_PICK_SYS, "\n".join(blocks), visitor, max_tokens=32 * len(rows) + 8)
        except llm.LLMUnavailable as e:
            return {r["id"]: {"status": "unavailable", "message": str(e)} for r in rows}
        text, tier, label = res["text"].strip(), res["tier"], res["label"]
    out = {}
    for r in rows:
        m = re.search(rf"(?m)^\s*{r['id']}\s*[:.)]\s*(.+)$", text)
        mine = m.group(1) if m else (text if len(rows) == 1 else "")
        valid = {c["id"] for c in r["candidates"][:4]}
        cited = list(dict.fromkeys(verify.cited_ids(mine)))
        good = [c for c in cited if c in valid]
        bad = [c for c in cited if c not in valid]
        res_row = {"tier": tier, "label": label, "raw": mine[:200], "dropped_ids": bad}
        if good:
            out[r["id"]] = {**res_row, "status": "suggested", "sku": good[0], "reason": _reason(mine)}
        else:
            out[r["id"]] = {**res_row, "status": "dropped" if bad else "none"}
    return out


def _reason(text: str) -> str:
    parts = re.split(r"\s[-\u2013\u2014]\s", text, maxsplit=1)
    return parts[1].strip()[:140] if len(parts) > 1 else ""


def _template(n_priced: int, n_lines: int, total: float, pending: int) -> str:
    s = f"Quoted {n_priced} of {n_lines} lines for ${total:,.2f}."
    return s + (f" {pending} line(s) need review before they can be priced." if pending else " Every line is priced.")


def build_rows(sid: str, text: str) -> list[dict]:
    ov = store.overrides(sid)
    rows = []
    lines = [ln.strip()[:200] for ln in text.splitlines() if ln.strip()][:MAX_LINES]
    for i, ln in enumerate(lines, 1):
        r = match_line(ln)
        r["id"] = f"L{i}"
        o = ov.get(ln)
        r["override"] = o
        eff = o["sku"] if o else r["sku"]
        r["effective_sku"] = eff
        r["effective_label"] = BY_ID[eff].label if eff else None
        qty = (r["spec"] or {}).get("qty")
        r["qty"] = qty
        r["unit_price"] = r["line_total"] = r["discount_pct"] = r["stock_note"] = None
        if eff and qty:
            s = BY_ID[eff]
            lt = quote.line_total(s.price, qty)
            r["unit_price"], r["line_total"], r["discount_pct"] = s.price, lt["total"], lt["discount_pct"]
            if s.stock < qty:
                r["stock_note"] = f"Only {s.stock} in stock for {qty}: partial ship or backorder."
        elif eff and not qty:
            r["stock_note"] = "No quantity found on the line; not priced."
        rows.append(r)
    return rows


def analyze(sid: str, text: str, provider: str, visitor: str, simulate_bad: bool = False) -> dict:
    rows = build_rows(sid, text)
    use_llm = provider == "llm" and (llm.configured() or simulate_bad)
    amb = [r for r in rows if r["class"] == "ambiguous" and r["candidates"] and not r["override"]][:MAX_LLM_ROWS]
    for r in rows:
        r["suggestion"] = None
    priced = [r for r in rows if r["line_total"] is not None]
    total = quote.quote_total([r["line_total"] for r in priced])
    pending = len(rows) - len(priced)
    if use_llm:
        with ThreadPoolExecutor(max_workers=2) as ex:
            note = ex.submit(_narrate, rows, priced, total, pending, True, visitor, simulate_bad)
            picks = ex.submit(_suggest_all, amb, visitor, simulate_bad).result() if amb else {}
            narr = note.result()
        for r in amb:
            r["suggestion"] = picks[r["id"]]
            if picks[r["id"]].get("dropped_ids"):
                store.log(sid, "model_ids_dropped", {"line": r["id"], "dropped": picks[r["id"]]["dropped_ids"]})
    else:
        narr = _narrate(rows, priced, total, pending, False, visitor, simulate_bad)
    if narr["overridden"]:
        store.log(sid, "narration_overridden", {"drift": narr["verification"]["drift"], "dropped": narr["verification"]["dropped_ids"]})
    store.log(sid, "analyze", {"lines": len(rows), "priced": len(priced), "total": total, "provider": "llm" if use_llm else "offline"})
    counts = {c: sum(r["class"] == c for r in rows) for c in ("matched", "ambiguous", "no_match", "refuse")}
    return {"rows": rows, "counts": counts, "model_used": use_llm,
            "quote": {"lines": len(rows), "priced": len(priced), "pending": pending, "total": total, "narration": narr}}


def _narrate(rows, priced, total, pending, use_llm, visitor, simulate_bad) -> dict:
    template = _template(len(priced), len(rows), total, pending)
    allowed = {"total": total, "lines": float(len(rows)), "priced": float(len(priced)), "pending": float(pending)}
    for r in priced:
        allowed[f"{r['id']}_total"] = r["line_total"]
        allowed[f"{r['id']}_qty"] = float(r["qty"])
        allowed[f"{r['id']}_unit"] = r["unit_price"]
        allowed[f"{r['id']}_disc"] = float(r["discount_pct"])
    valid = {r["effective_sku"] for r in priced}
    if not use_llm or not priced:
        return {"text": template, "source": "template", "tier": None, "label": "", "overridden": False,
                "verification": {"ok": True, "drift": [], "dropped_ids": []}, "model_text": None}
    if simulate_bad:
        first = min(valid, default="")
        raw, tier, label = (f"Your quote covers {len(priced)} lines at a total of ${total * 1.18:,.2f}, shipping {first} "
                            "and HHCS-M8x1.25-45-8.8-ZN."), "simulated", "Deliberately wrong model output, injected to show verification."
    else:
        facts = f"Lines quoted: {len(priced)} of {len(rows)}. Quote total: ${total:,.2f}. Lines needing review: {pending}."
        try:
            r = llm.chat(_NOTE_SYS, facts, visitor, max_tokens=70)
            raw, tier, label = r["text"].strip(), r["tier"], r["label"]
        except llm.LLMUnavailable as e:
            return {"text": template, "source": "template", "tier": None, "label": f"Model unavailable ({e}); template used.",
                    "overridden": False, "verification": {"ok": True, "drift": [], "dropped_ids": []}, "model_text": None}
    v = verify.check_narration(raw, valid, allowed)
    return {"text": raw if v["ok"] else template, "source": "model" if v["ok"] else "template", "tier": tier, "label": label,
            "overridden": not v["ok"], "verification": v, "model_text": raw}

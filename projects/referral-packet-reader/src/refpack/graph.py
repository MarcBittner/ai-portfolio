"""The question graph: index, retrieve, extract, verify, gate. A failed check widens the search once. Every step is traced."""
import re
import time

from refpack import data, retrieve

MODES = ("words", "trigram", "hybrid")

# field -> search words, and patterns whose first group is the value.
FIELDS = {
    "reason": ("reason for referral referred", [r"reason for referral:?\s*(.+?)\.?$"]),
    "thinner": ("blood thinner anticoagulant apixaban warfarin rivaroxaban heparin",
                [r"\b(apixaban|warfarin|rivaroxaban|heparin|dabigatran)\b", r"\b(no) anticoagulant"]),
    "allergy": ("allergy allergies allergic reaction", [r"allerg[a-z ]*?(?:recorded this admission)?:\s*([A-Za-z]+)"]),
    "a1c": ("hemoglobin a1c hba1c", [r"a1c\s*([\d.]+)\s*%"]),
    "egfr": ("egfr kidney function filtration", [r"egfr\s*(\d+)"]),
    "followup": ("follow-up follow up due recheck see within", [r"(?:follow-up|recheck)\b.*?\b(?:in|within) (\d+ weeks?)"]),
    "member": ("insurance member id", [r"member id[^:]*:\s*([A-Z]{2}-\d{4}-\d{4})"]),
    "smoking": ("smoking smoker tobacco cigarettes", [r"\b(former|current|never) smoker"]),
}


def lines_of(packet: str, extra: str = "") -> list[dict]:
    out = [{"id": f"{pid}.{n}", "date": date, "kind": kind, "text": t}
           for pid, date, kind, rows in data.PACKETS[packet]["pages"] for n, t in enumerate(rows, 1)]
    added = [t.strip()[:300] for t in extra.splitlines() if t.strip()][:20]
    out += [{"id": f"yours.{n}", "date": "2026-12-30", "kind": "Page you added", "text": t} for n, t in enumerate(added, 1)]
    return out


def _value(field: str, text: str) -> str:
    # Family history and stopped drugs are not the patient's current state.
    if re.search(r"family history|\bmother\b|\bfather\b", text, re.I) or re.search(r"\bstopped\b", text, re.I):
        return ""
    for pat in FIELDS[field][1]:
        m = re.search(pat, text, re.I)
        if m:
            v = m.group(1).strip()
            return "none" if v.lower() == "no" else v
    return ""


def verify(value: str, line: str) -> bool:
    return (value == "none" and re.search(r"\bno anticoagulant", line, re.I) is not None) or value.lower() in line.lower()


def run(packet: str, field: str, mode: str = "hybrid", k: int = 4, ocr: bool = True, dated: bool = True, extra: str = "") -> dict:
    spans: list[dict] = []
    t_all = time.perf_counter()

    def span(name, t0, **info):
        spans.append({"step": name, "ms": round((time.perf_counter() - t0) * 1000, 2), **info})

    t0 = time.perf_counter()
    lines = lines_of(packet, extra)
    texts = [retrieve.clean(ln["text"]) if ocr else ln["text"] for ln in lines]
    fixed = sum(a != ln["text"] for a, ln in zip(texts, lines, strict=True))
    span("index", t0, lines=len(lines), repaired=fixed)

    answer, hits, tried = None, [], []
    for attempt, width in enumerate((k, k * 3), 1):
        t0 = time.perf_counter()
        ranked = retrieve.rank(FIELDS[field][0], texts, mode)[:width]
        hits = [{"id": lines[i]["id"], "date": lines[i]["date"], "score": round(s, 3), "text": texts[i]} for i, s in ranked]
        span("retrieve", t0, attempt=attempt, mode=mode, k=width, hits=hits)
        t0 = time.perf_counter()
        tried = [{"id": h["id"], "date": h["date"], "value": _value(field, h["text"]), "text": h["text"]} for h in hits]
        found = [c for c in tried if c["value"]]
        if dated:
            found.sort(key=lambda c: c["date"], reverse=True)  # stable: rank order within a date
        span("extract", t0, attempt=attempt, rule="newest page first" if dated else "best match first",
             candidates=[{"id": c["id"], "value": c["value"]} for c in found])
        if found:
            answer = found[0]
            break

    t0 = time.perf_counter()
    ok = bool(answer) and verify(answer["value"], answer["text"])
    span("verify", t0, check="value appears in the cited line", passed=ok)

    t0 = time.perf_counter()
    reasons = []
    if not ok:
        reasons.append("no supported answer in the packet")
    else:
        others = sorted({c["value"].lower() for c in tried if c["value"]} - {answer["value"].lower()})
        if others:
            reasons.append("another page says: " + ", ".join(others))
        if len(spans) > 4:
            reasons.append("found only after widening the search")
    span("gate", t0, to_clinician=bool(reasons), reasons=reasons)
    return {"field": field, "value": answer["value"] if ok else None, "cite": answer["id"] if ok else None,
            "review": bool(reasons), "reasons": reasons, "spans": spans,
            "ms": round((time.perf_counter() - t_all) * 1000, 2)}


def stage_of_failure(result: dict, gold: tuple[str, str]) -> str:
    """Where a wrong answer was lost: the search never returned the right line, or a later step passed it over."""
    line, value = gold
    if (result["value"] or "").lower() == value.lower():
        return ""
    seen = [h["id"] for s in result["spans"] if s["step"] == "retrieve" for h in s["hits"]]
    return "retrieval" if line not in seen else "extraction"


def evaluate(mode: str = "hybrid", k: int = 4, ocr: bool = True, dated: bool = True) -> dict:
    rows = []
    for packet, gold in data.GOLD.items():
        for field, g in gold.items():
            r = run(packet, field, mode, k, ocr, dated)
            rows.append({"packet": packet, "field": field, "want": g[1], "got": r["value"], "cite": r["cite"],
                         "lost_at": stage_of_failure(r, g), "review": r["review"]})
    wrong = [r for r in rows if r["lost_at"]]
    return {"total": len(rows), "correct": len(rows) - len(wrong),
            "wrong_unflagged": sum(1 for r in wrong if not r["review"]), "rows": rows}

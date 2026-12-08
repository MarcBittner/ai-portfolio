"""Quote comparison: code finds the gaps, the model only words the note, and the note is checked against the numbers."""
from __future__ import annotations

import re

from . import llm
from .data import QUOTES, REQUIREMENT
from .extract import normalise


def parse(text: str) -> dict:
    def money(label: str):
        m = re.search(rf"{label}: *(\$[\d,]+)", text)
        return normalise("revenue", m.group(1)) if m else None

    def items(label: str):
        m = re.search(rf"{label}: *(.+)", text)
        return [x.strip().lower() for x in m.group(1).split(",")] if m else []

    return {"premium": money("Premium"), "occurrence_limit": money("Each occurrence limit"), "aggregate_limit": money("General aggregate"),
            "deductible": money("Deductible"), "includes": items("Includes"), "exclusions": items("Exclusions")}


def gaps(q: dict, req: dict = REQUIREMENT) -> list[str]:
    out = []
    for key, label in (("occurrence_limit", "occurrence limit"), ("aggregate_limit", "aggregate limit")):
        if q[key] is None or q[key] < req[key]:
            out.append(f"{label} ${q[key] or 0:,} is below the required ${req[key]:,}")
    if q["deductible"] is None or q["deductible"] > req["max_deductible"]:
        out.append(f"deductible ${q['deductible'] or 0:,} is above the ${req['max_deductible']:,} maximum")
    for cov in req["must_cover"]:
        if cov in q["exclusions"]:
            out.append(f"EXCLUDES {cov}")
        elif cov not in q["includes"]:
            out.append(f"silent on {cov}")
    return out


def compare(quotes: dict[str, str] = QUOTES) -> dict:
    rows = [{"carrier": name, **parse(text), "source": text} for name, text in quotes.items()]
    for r in rows:
        r["gaps"] = gaps(r)
    clean = sorted((r for r in rows if not r["gaps"] and r["premium"]), key=lambda r: r["premium"])
    cheapest = min((r for r in rows if r["premium"]), key=lambda r: r["premium"])
    return {"rows": rows, "recommended": clean[0]["carrier"] if clean else None, "cheapest": cheapest["carrier"], "requirement": REQUIREMENT}


def template_note(c: dict) -> str:
    rec = next((r for r in c["rows"] if r["carrier"] == c["recommended"]), None)
    lines = [f"We recommend {rec['carrier']} at ${rec['premium']:,}: it meets every requirement." if rec else "No quote meets every requirement."]
    for r in c["rows"]:
        if r["gaps"]:
            lines.append(f"{r['carrier']} (${r['premium']:,}) falls short: {'; '.join(r['gaps'])}.")
    return " ".join(lines)


def check_note(note: str, c: dict) -> str | None:
    allowed = {r[k] for r in c["rows"] for k in ("premium", "occurrence_limit", "aggregate_limit", "deductible") if r[k]}
    allowed |= {c["requirement"][k] for k in ("occurrence_limit", "aggregate_limit", "max_deductible")}
    premiums = [r["premium"] for r in c["rows"]]
    allowed |= {abs(a - b) for a in premiums for b in premiums}
    for m in re.findall(r"\$[\d,]*\d(?:\.\d+)?(?:\s?(?:million\b|[MmKk]\b))?", note):
        if normalise("revenue", m) not in allowed:
            return f"states {m}, which is not in any quote"
    if c["recommended"] and c["recommended"] not in note:
        return f"does not name the recommended carrier {c['recommended']}"
    other = [r["carrier"] for r in c["rows"] if r["carrier"] != c["recommended"]]
    if any(re.search(rf"\brecommend(?:ing)? (?:the )?{re.escape(o)}", note, re.I) for o in other):
        return "recommends a carrier the checks rejected"
    return None


def draft_note(c: dict, visitor: str = "") -> dict:
    facts = template_note(c)
    system = "Rewrite these facts as a short, plain note from an insurance broker to a client. Keep every number and carrier name exactly. Under 90 words."
    try:
        reply = llm.chat(system, facts, visitor, max_tokens=180)
    except llm.LimitReached:
        reply = None
    if reply is None:
        return {"note": facts, "source": llm.source_label(None), "rejected": None}
    problem = check_note(reply.text, c)
    if problem:
        return {"note": facts, "source": llm.source_label(reply, used_fallback=True), "rejected": {"draft": reply.text, "reason": problem}}
    return {"note": reply.text, "source": llm.source_label(reply), "rejected": None}

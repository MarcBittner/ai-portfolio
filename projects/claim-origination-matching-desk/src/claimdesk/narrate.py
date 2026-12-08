"""Model writes the memo; code checks citations and numbers, else a template answers."""

from __future__ import annotations

import re

from . import llm
from .data import AUTHORITIES
from .origination import Case

SYSTEM = ("Write one plain sentence of at most 30 words for a claims reviewer, no markdown. "
          "Use only the facts given and cite authorities like [A1]. Add no numbers.")


def facts_prompt(c: Case, for_model: bool = False) -> str:
    f = c.fields
    lines = [f"Kind: {f.kind}", f"Affected people: {f.count:,}" if f.count else "Affected people: unknown",
             f"Data: {', '.join(f.data_types) or 'unknown'}",
             f"Verdict: {c.verdict}"]
    if not for_model:
        lines.append(f"Score: {c.score} (referral bar: 3)")
    if c.estimate_usd is not None:
        lines.append(f"Estimated recovery: ${c.estimate_usd:,}")
    lines += [f"Authority [{a}]: {AUTHORITIES[a]}" for a in c.authorities]
    return "\n".join(lines)


def template_memo(c: Case) -> str:
    cites = " ".join(f"[{a}]" for a in c.authorities)
    est = f" Estimated recovery ${c.estimate_usd:,}." if c.estimate_usd is not None else ""
    return f"{c.reason}{est} Authorities: {cites or 'none'}."


def _nums(s: str) -> set[str]:
    return {m.replace(",", "") for m in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}


def validate(text: str, c: Case, prompt: str) -> str | None:
    if not text.rstrip().endswith((".", "!")) or "*" in text or "#" in text:
        return "not a clean single-paragraph sentence"
    cited = set(re.findall(r"\[(A\d+)\]", text))
    if cited - set(c.authorities):
        return "cited an authority that was not retrieved: " + ", ".join(sorted(cited - set(c.authorities)))
    stray = _nums(re.sub(r"\[A\d+\]", "", text)) - _nums(prompt)
    if stray:
        return "stated a number that is not in the facts: " + ", ".join(sorted(stray))
    return None


def memo(c: Case, use_llm: bool = True, visitor: str = "") -> dict:
    prompt = facts_prompt(c)
    model_prompt = facts_prompt(c, for_model=True)
    base = {"in_tokens": 0, "out_tokens": 0}
    if use_llm and llm.configured():
        r = llm.chat(SYSTEM, model_prompt, visitor=visitor)
        if r is None:
            return {**base, "text": template_memo(c), "source": "template",
                    "note": "gateway unavailable or on its offline tier; deterministic template shown"}
        bad = validate(r.text, c, model_prompt)
        tier = f"{r.tier} model" + (f" ({r.label})" if r.label else "")
        usage = {"in_tokens": r.in_tokens or len(prompt) // 4, "out_tokens": r.out_tokens or len(r.text) // 4}
        if bad:
            return {**usage, "text": template_memo(c), "source": "template",
                    "note": f"{tier} output rejected by the checker ({bad}); template shown"}
        return {**usage, "text": r.text, "source": "model",
                "note": f"written by the {tier}; citations and numbers checked"}
    return {**base, "text": template_memo(c), "source": "template",
            "note": "no model used; deterministic template"}


MATCH_SYSTEM = ("Write one plain sentence of at most 30 words, no markdown, telling a person which "
                "claims they may be owed. Use only the facts given and add no numbers.")


def _usd(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def match_prompt(m: dict) -> str:
    lines = [f"Total owed from eligible claims: {_usd(m['total_cents'])}"]
    for r in m["results"]:
        pay = f", payout {_usd(r['payout_cents'])}" if r["payout_cents"] else ""
        lines.append(f"{r['name']}: {r['status']}{pay}")
    return "\n".join(lines)


def match_summary(m: dict, use_llm: bool = True, visitor: str = "") -> dict:
    prompt = match_prompt(m)
    elig = sum(r["status"] == "eligible" for r in m["results"])
    locked = sum(r["status"] == "locked" for r in m["results"])
    text = (f"{elig} claim(s) match, worth {_usd(m['total_cents'])} in total."
            + (f" {locked} more need your permission to check." if locked else ""))
    if use_llm and llm.configured():
        r = llm.chat(MATCH_SYSTEM, prompt, max_tokens=60, visitor=visitor)
        if r is not None:
            tier = f"{r.tier} model" + (f" ({r.label})" if r.label else "")
            stray = _nums(r.text) - _nums(prompt)
            if not r.text.rstrip().endswith((".", "!")) or "*" in r.text:
                bad = "unfinished text"
            elif stray:
                bad = "stated " + ", ".join(sorted(stray))
            else:
                return {"text": r.text, "source": "model", "note": f"written by the {tier}; numbers checked"}
            return {"text": text, "source": "template",
                    "note": f"{tier} output rejected ({bad}); template shown"}
    return {"text": text, "source": "template", "note": "deterministic template"}

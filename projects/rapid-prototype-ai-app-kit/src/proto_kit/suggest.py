"""Model-assisted parts. Output is kept only if code can check it against the brief."""

from __future__ import annotations

import re

from . import llm

SYSTEM_RISK = (
    "Pick one risk a CTO should worry about. Copy ONE sentence from the brief exactly. "
    "Answer in this format and nothing else:\nRISK: <short title> | QUOTE: <that sentence>\n"
    "Example:\nRISK: Scope is large for the team | QUOTE: We have 2 engineers and an 8 week deadline."
)
SYSTEM_SUMMARY = "Rewrite the text as one clear sentence. Keep every number."
LINE = re.compile(r"RISK:\s*(.+?)\s*[|.]?\s*QUOTE:\s*(.+)", re.S)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().strip("\"'“”").lower().rstrip(".")


def check_suggestion(raw: str, brief: str, existing: list[str]) -> dict:
    m = LINE.search(raw or "")
    if not m:
        return {"valid": False, "reason": "not in the RISK | QUOTE format", "title": "", "quote": ""}
    title, quote = m.group(1).strip().strip("\"'"), m.group(2).strip().splitlines()[0].strip()
    base = {"title": title[:90], "quote": quote[:200]}
    if len(_norm(quote)) < 12 or _norm(quote) not in _norm(brief):
        return {**base, "valid": False, "reason": "quote is not in the brief"}
    if len(title) < 5 or len(title.split()) > 14:
        return {**base, "valid": False, "reason": "title is empty or too long"}
    if any(_norm(title) == _norm(e) for e in existing):
        return {**base, "valid": False, "reason": "already in the risk list"}
    return {**base, "valid": True, "reason": "quote found in the brief"}


def deterministic_summary(client: str, risks: list[dict], plan: dict) -> str:
    high = sum(r["severity"] == "high" for r in risks)
    fit = "fits" if plan["fits"] else "does not fit"
    return (f"{len(risks)} risks, {high} high. {client.split(' (')[0]}: {plan['effort_after_cuts']:g} "
            f"engineer-weeks of work {fit} in {plan['capacity_eng_weeks']:g} available over {plan['weeks']} weeks.")


def summary(client: str, risks: list[dict], plan: dict, visitor: str) -> dict:
    base = deterministic_summary(client, risks, plan)
    n = len(risks)
    need = [str(n), f"{plan['effort_after_cuts']:g}", f"{plan['capacity_eng_weeks']:g}"]
    reply = llm.chat(SYSTEM_SUMMARY, f"Text: {base}", visitor, 60)
    if reply and all(re.search(rf"(?<![\d.]){re.escape(x)}(?![\d])", reply.text) for x in need):
        return {"text": reply.text, "source": llm.source_label(reply), "ai": True}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None), "ai": False}


def suggest_risk(brief: str, existing: list[str], visitor: str) -> tuple[dict | None, str]:
    reply = llm.chat(SYSTEM_RISK, f"Brief: {brief}", visitor, 60)
    if reply is None:
        return None, llm.source_label(None)
    return {**check_suggestion(reply.text, brief, existing), "raw": reply.text[:300]}, llm.source_label(reply)

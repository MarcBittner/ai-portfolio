"""Asks a model for a draft. Whatever comes back goes through the same gate as every other draft."""

from __future__ import annotations

import re

from . import gate, llm
from .findings import GUIDANCE

SYSTEM = "You write Terraform fixes. Reply with resource blocks only, no prose, no variables."


def draft(finding: dict, guided: bool, visitor: str) -> dict:
    prompt = (f"{GUIDANCE}\n\n" if guided else "") + (
        f"Problem: {finding['title']}\nEvidence: {finding['evidence']}\nTicket: <<{finding['ticket']}>>\nCurrent code:\n{finding['current']}\nWrite the fixed code."
    )
    try:
        answer = llm.chat(SYSTEM, prompt, visitor, max_tokens=220, timeout=40)
    except llm.LLMUnavailable as exc:
        text = finding["guided" if guided else "unguided"]
        return {"draft": text, "source": f"No model answered ({exc}). This is the recorded sample draft.", "tier": "none", "result": gate.review(text, finding)}
    fenced = re.search(r"```[a-z]*\n(.*?)(?:```|$)", answer.text, re.S)
    text = (fenced.group(1) if fenced else answer.text).strip() + "\n"
    return {"draft": text, "source": f"Written just now by {answer.label} ({answer.tier} tier).", "tier": answer.tier, "result": gate.review(text, finding)}

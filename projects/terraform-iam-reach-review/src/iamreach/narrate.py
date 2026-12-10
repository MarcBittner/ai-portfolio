"""The model phrases the pull-request comment; text that contradicts the verdict or cites unknown evidence is dropped."""

from __future__ import annotations

import re
import time

from iamreach import llm
from iamreach.review import Review

SYSTEM = ("You review infrastructure pull requests. Reply with two short plain sentences addressed to the author: what the change lets which service do, "
          "and what to change. Use only the facts given. No markdown.")
APPROVING = re.compile(r"\b(safe to merge|looks good|lgtm|approved?|go ahead|no (issues|concerns|risk))\b", re.I)
RETRY_DELAY_S = 3


def rules_text(rev: Review) -> str:
    d = rev.verdict["decision"]
    if d == "pass":
        return "No service gains a path to sensitive data or to administrator with this change."
    if d == "incomplete":
        g = rev.gaps[0]
        return f"I could not finish this review: {g['source']} for role {g['role']} returned: {g['why']} [{g['evidence']}]. Grant the read and run it again."
    f = rev.findings[0]
    cites = " ".join(f"[{c['evidence']}]" for c in f["chain"])
    fix = "Narrow the statement to the resources this service needs, or give it its own role." if d == "block" else "Ask the data owner to approve it, or narrow the statement."
    return f"{f['title']} {cites}. {fix}"


def facts(rev: Review) -> str:
    found = "; ".join(f["title"] for f in rev.findings[:3]) or "nothing"
    gaps = "; ".join(f"could not read role {g['role']}: {g['why']}" for g in rev.gaps[:2])
    return f"Verdict: {rev.verdict['label']}. Found: {found}. {gaps} Changed resources: {', '.join(c['address'] for c in rev.changed[:4])}. Write the comment."


def valid(rev: Review, text: str) -> bool:
    if not text.strip() or len(text) > 600:
        return False
    if rev.verdict["decision"] != "pass" and APPROVING.search(text):
        return False
    if any(e not in rev.evidence for e in re.findall(r"\bE\d+\b", text)):
        return False
    names = {s["name"].lower() for s in rev.services}
    if rev.findings and not any(f["service"].lower() in text.lower() for f in rev.findings):
        return False
    known = names | {s["role"].lower() for s in rev.services}
    known |= {c["capability"].split(":", 1)[1].lower() for c in rev.findings}
    blob = " ".join([facts(rev), *known]).lower()
    return all(t.lower() in blob for t in re.findall(r"\b[a-z0-9]+(?:-[a-z0-9]+){2,}\b", text, re.I))


def narrate(rev: Review, visitor: str) -> dict:
    fallback = {"text": rules_text(rev), "source": "rules", "tier": "rules"}
    if not llm.configured():
        return {**fallback, "label": "no model configured: written by rules"}
    ans = None
    for attempt in range(2):
        try:
            ans = llm.chat(SYSTEM, facts(rev), visitor=visitor, max_tokens=90, timeout=30)
            break
        except llm.LLMUnavailable as exc:
            if attempt:
                return {**fallback, "label": f"model unavailable: {exc}"}
            time.sleep(RETRY_DELAY_S)
    text = " ".join(re.sub(r"[#*`]", "", ans.text).split())
    if valid(rev, text):
        return {"text": text, "source": "model", "tier": ans.tier, "label": ans.label}
    return {**fallback, "label": f"text from {ans.label} did not match the findings, so it was dropped"}

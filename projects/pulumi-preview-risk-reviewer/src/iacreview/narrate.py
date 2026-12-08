"""The model phrases the review comment; text that contradicts the verdict or names an unknown resource is dropped."""

from __future__ import annotations

import re
import time

from iacreview import llm
from iacreview.review import Review

SYSTEM = "You are an infrastructure reviewer. Reply with two plain sentences, a pull-request comment on a Pulumi change. Use only the facts given. No markdown, no lists, no numbers."
APPROVING = re.compile(r"\b(safe to apply|looks good|lgtm|approved?|go ahead)\b", re.I)
RETRY_DELAY_S = 3
GENERIC = {"on-call", "one-off", "multi-cloud", "roll-back", "re-create", "read-only", "pre-apply", "fail-over", "long-lived", "single-cloud", "in-place"}


def facts(rev: Review) -> str:
    v = rev.verdict
    items = "; ".join(f["title"] for f in rev.findings[:3]) or "nothing matched"
    return f"The change targets the {rev.ctx['stack']} stack. The reviewer verdict is: {v['label']}. What was found: {items}. Write the comment."


def rules_text(rev: Review) -> str:
    v, stack = rev.verdict, rev.ctx["stack"]
    if v["decision"] == "apply":
        return f"No rule matched in the {stack} preview, so it can be applied."
    top = rev.findings[0]["title"]
    if v["decision"] == "block":
        return f"Blocked for {stack}: {top}. It cannot be approved until the program changes."
    return f"{stack} can be applied once {len(rev.findings)} condition(s) are acknowledged; the first is that {top[0].lower() + top[1:]}."


def _known(rev: Review) -> set[str]:
    names = {rev.ctx["stack"], rev.ctx["cluster"], rev.ctx["sibling"]["stack"]}
    for s in rev.ctx["steps"]:
        names |= {s["name"], *s["name"].split("/")}
    return {n.lower() for n in names}


def valid(rev: Review, text: str) -> bool:
    if not text.strip() or len(text) > 500:
        return False
    if rev.verdict["decision"] == "block" and APPROVING.search(text):
        return False
    tokens = {t.lower() for t in re.findall(r"\b[a-z0-9]+(?:-[a-z0-9]+)+\b", text, re.I)}
    return tokens <= _known(rev) | GENERIC


def narrate(rev: Review, visitor: str) -> dict:
    if not llm.configured():
        return {"text": rules_text(rev), "source": "rules", "tier": "rules", "label": "no model configured: written by rules"}
    ans = None
    for attempt in range(2):
        try:
            ans = llm.chat(SYSTEM, facts(rev), visitor=visitor, max_tokens=60, timeout=25)
            break
        except llm.LLMUnavailable as exc:
            if attempt:
                return {"text": rules_text(rev), "source": "rules", "tier": "rules", "label": f"model unavailable: {exc}"}
            time.sleep(RETRY_DELAY_S)
    assert ans is not None
    text = " ".join(re.sub(r"[#*`]", "", ans.text).split())
    if valid(rev, text):
        return {"text": text, "source": "model", "tier": ans.tier, "label": ans.label}
    return {"text": rules_text(rev), "source": "rules", "tier": "rules",
            "label": f"model text from {ans.label} contradicted the verdict or named an unknown resource, so it was dropped"}

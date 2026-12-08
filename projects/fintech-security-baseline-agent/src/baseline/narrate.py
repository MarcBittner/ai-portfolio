"""Model phrasing of one finding's severity reasoning. Code owns the severity; the model may not change it."""

import re

from baseline import llm

SYSTEM = ("You are a security engineer writing for a bank partner. In two short sentences explain why the "
          "finding matters and the first fix. Do not state a severity. Plain words.")
_SEVERITY_WORD = re.compile(r"\b(critical|high|medium|low)\b", re.I)


def explain(finding: dict, visitor: str = "") -> dict:
    template = {"text": f"{finding['why']} Fix: {finding['fix']}", "source": "template", "tier": "offline",
                "label": "deterministic text written with the check; no model used"}
    prompt = (f"Finding: {finding['title']}. Control {finding['control']}. Evidence: "
              f"{finding['evidence'][0]['excerpt'][:120]}")
    got = llm.chat(SYSTEM, prompt, visitor, max_tokens=60)
    if not got or not got["text"] or len(got["text"]) > 700:
        return template
    if _SEVERITY_WORD.search(got["text"]):
        return {**template, "label": "model answer discarded (it stated a severity); template shown"}
    return {"text": got["text"], "source": "model", "tier": got["tier"],
            "label": got["label"] or got["tier"], "model": got["model"], "ms": got["ms"]}

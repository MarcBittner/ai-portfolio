"""Model phrasing of one finding's reasoning and of a change's threat model. Code owns every severity, risk level
and approver; a model answer that states one is discarded."""

import re

from supplychain import llm

SYSTEM = ("You are a security engineer writing for an enterprise customer's security reviewer. In two short "
          "sentences explain why the finding matters and the first fix. Do not state a severity. Plain words.")
CHANGE_SYSTEM = ("You are a security engineer. In two short sentences tell the approver what could go wrong with "
                 "this fleet change. Do not state a risk level or name approvers. Plain words.")
_LEVEL_WORD = re.compile(r"\b(critical|high|medium|low|forbidden|approve[sd]?|security team)\b", re.I)


def _checked(got, template: dict) -> dict:
    if not got or not got["text"] or len(got["text"]) > 700:
        return template
    if _LEVEL_WORD.search(got["text"]):
        return {**template, "label": "model answer discarded (it stated a level or an approver); template shown"}
    return {"text": got["text"], "source": "model", "tier": got["tier"],
            "label": got["label"] or got["tier"], "model": got["model"], "ms": got["ms"]}


def explain(finding: dict, visitor: str = "") -> dict:
    template = {"text": f"{finding['why']} Fix: {finding['fix']}", "source": "template", "tier": "offline",
                "label": "deterministic text written with the check; no model used"}
    prompt = (f"Finding: {finding['title']}. Control {finding['control']}. Evidence: "
              f"{finding['evidence'][0]['excerpt'][:120]}")
    return _checked(llm.chat(SYSTEM, prompt, visitor, max_tokens=60), template)


def summarise_change(tm: dict, visitor: str = "") -> dict:
    top = "; ".join(f"{t['category']}: {t['threat']}" for t in tm["threats"][:2])
    template = {"text": f"{len(tm['threats'])} threats found by rule. First: {top}.", "source": "template",
                "tier": "offline", "label": "deterministic text from the rule table; no model used"}
    return _checked(llm.chat(CHANGE_SYSTEM, f"Change: {tm['title']}. Threats: {top[:200]}", visitor, max_tokens=60),
                    template)

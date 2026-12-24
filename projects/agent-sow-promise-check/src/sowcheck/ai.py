"""Scope section drafting. The model writes it; the same checker that judges the SOW judges the draft.

The gateway is OpenAI-compatible and supplies its own key and model name."""
import json
import os
import re
import urllib.request

from . import rules
from .models import MAX_SOW, Deal

SYSTEM = ("You write the technical scope section of a statement of work for an AI agent project. Use only the facts "
          "given and copy figures exactly. Keep step names as written, in quotes. Name each step that a "
          "person approves in a sentence that says so. Name client duties and how work is accepted. "
          "Never promise savings, guarantee anything, or use the words all, any or every. Plain sentences, "
          "under 180 words, no headings, no lists.")


def rule_draft(deal: Deal) -> str:
    est = rules.estimate(deal)
    reachable = [s for s in deal.steps if s.access != "none"]
    lines = [rules.autonomy_rewrite(deal.steps), rules.integration_rewrite(deal.steps),
             rules.accuracy_rewrite(deal.steps),
             f"Delivery is planned for {est['weeks_buffered']} weeks, counted from the day client access and labelled "
             "cases arrive.",
             f"The client will provide test access and labelled cases for {rules.names(reachable or deal.steps)} "
             "before build starts.",
             "Acceptance is a test run on client-labelled cases held back from the build.",
             rules.price_clause(est) if deal.contract == "split" else ""]
    return "\n".join(x for x in lines if x)


def facts(deal: Deal) -> str:
    return f"Engagement: {deal.title}\n{rule_draft(deal)}"


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".").removesuffix(".0") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def unsaid_limit(text: str, deal: Deal) -> str:
    """A step held below 'acts alone' that the draft does not say is held."""
    needs = {"approve": r"approves|approved by|approval (?:by|from|of)", "suggest": "suggest", "manual": "manual"}
    lines = [x.lower() for x in rules.sentences(text)]
    for s in deal.steps:
        word, name = needs.get(rules.ceiling(s)[0]), s.name.lower()
        said = [x.replace(name, "") for x in lines if name in x]
        if word and not any(re.search(word, x) and not re.search(r"\b(?:no|not|never|without)\b", x) for x in said):
            return f"did not say how far the agent may go on \"{s.name}\""
    return ""


def problem(text: str, deal: Deal) -> str:
    if len(text) > MAX_SOW:
        return "is too long"
    extra = sorted(numbers(rules.digits(text)) - numbers(facts(deal)))
    if extra:
        return f"used figures that are not in the discovery facts ({', '.join(extra[:5])})"
    result = rules.check(deal.model_copy(update={"sow": text}))
    bad = [x for x in result["lines"] if x["findings"]]
    if bad:
        return f"made a promise the checker flags: \"{bad[0]['text'][:120]}\""
    if result["document"]:
        return f"left something out. {result['document'][0]['why']}"
    return unsaid_limit(text, deal)


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 400}).encode(),
        headers={"content-type": "application/json", "user-agent": "agent-sow-promise-check"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def draft(deal: Deal, chat=gateway) -> dict:
    reason = "No model is connected, so the rules wrote this"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, f"Facts:\n{facts(deal)}")
            why = problem(text, deal)
            if not why:
                return {"text": text, "source": label, "by_model": True,
                        "checked": "Passed the same checks as your SOW, and its figures are all in the discovery facts"}
            reason = f"Model draft rejected: it {why}"
        except Exception:  # any failure of the other system must end in the rule draft, never a 500
            reason = "The model did not answer, so the rules wrote this"
    return {"text": rule_draft(deal), "source": "Rule-based draft (no model)", "by_model": False, "checked": reason}

"""Scope section drafting. The model writes it; the same checker that judges the SOW judges the draft."""
import json
import os
import re
import urllib.request

from . import rules
from .models import Deal

SYSTEM = ("You write the technical scope section of a statement of work for an AI agent project. Use only the facts "
          "given and copy figures exactly. Say what a person approves. Name client duties and how work is accepted. "
          "Never promise savings, guarantee anything, or use the words all, any or every. Plain sentences, "
          "under 180 words, no headings, no lists.")


def rule_draft(deal: Deal) -> str:
    est = rules.estimate(deal)
    reachable = [s for s in deal.steps if s.access != "none"]
    lines = [rules.autonomy_rewrite(deal.steps), rules.integration_rewrite(deal.steps),
             rules.accuracy_rewrite(deal.steps),
             f"Delivery is planned for {est['weeks_p80']} weeks, counted from the day client access and labelled "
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


def problem(text: str, deal: Deal) -> str:
    extra = sorted(numbers(text) - numbers(facts(deal)))
    if extra:
        return f"used figures that are not in the discovery facts ({', '.join(extra[:5])})"
    result = rules.check(deal.model_copy(update={"sow": text[:6000]}))
    bad = [x for x in result["lines"] if x["findings"]]
    if bad:
        return f"made a promise the checker flags: \"{bad[0]['text'][:120]}\""
    if result["document"]:
        return "left out client duties or acceptance"
    low = text.lower()
    held = [s for s in deal.steps if rules.ceiling(s)[0] == "approve"]
    if held and "approv" not in low:
        return "did not say that a person approves the held actions"
    return ""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 400}).encode(),
        headers={"content-type": "application/json", "user-agent": "agent-sow-promise-check"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def draft(deal: Deal, chat=gateway) -> dict:
    reason = "No model is configured"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, f"Facts:\n{facts(deal)}")
            why = problem(text, deal)
            if not why:
                return {"text": text, "source": label, "by_model": True,
                        "checked": "Passed the same checks as your SOW, with no figure that is not in the facts"}
            reason = f"Model draft rejected: it {why}"
        except Exception:  # any failure of the other system must end in the rule draft, never a 500
            reason = "The model did not answer"
    return {"text": rule_draft(deal), "source": "Rule-based draft (no model)", "by_model": False, "checked": reason}

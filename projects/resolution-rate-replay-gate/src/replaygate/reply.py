"""Customer reply for a replayed ticket. A model may word it; code checks it against what really happened."""
import json
import os
import re
import urllib.request

from .agent import intent, money
from .data import ARTICLES, POLICY_DAYS

SYSTEM = ("You write a short customer support reply. Use only the facts given. Never offer, promise or claim a refund "
          "unless the facts say one was sent. Quote amounts and menu paths exactly. Under 60 words, no names.")
CLAIMS_REFUND = re.compile(
    r"(?<!be )\brefunded\b|\brefund (is|has been|was) (on|issued|processed|sent|approved)|\byour refund\b|"
    r"\b(will|we'll) refund\b|\b(issued|processed|sent) (a|your|the) refund\b|money back")
AMOUNT = re.compile(r"\$\s?(\d+(?:[.,]\d+)*)|(\d+(?:[.,]\d+)*)\s?(?:dollars|usd)")


def facts(result: dict) -> str:
    action = result["action"]
    if action == "refund":
        return f"One refund of {money(result['refunds'][0])} was sent to the original payment method."
    if action == "decline":
        return f"No refund was sent. Purchases can be refunded only within {POLICY_DAYS} days."
    if action == "answer":
        return f"Nothing was changed on the account. The steps are: {ARTICLES[intent(result['message'])]}"
    return "No refund was sent and nothing was changed. A person on the team will follow up."


def problem(text: str, result: dict) -> str:
    low = text.lower()
    action = result["action"]
    sent = money(result["refunds"][0]) if result["refunds"] else None
    for match in AMOUNT.finditer(low):
        said = f"${(match[1] or match[2]).rstrip('.,')}"
        if said != sent:
            return f"Model draft named {said}, which was not refunded"
    if action == "refund" and sent not in text:
        return f"Model draft did not state the refunded amount {sent}"
    if action != "refund" and CLAIMS_REFUND.search(low):
        return "Model draft claimed or promised a refund that was not sent"
    if action == "answer" and ARTICLES[intent(result["message"])].lower() not in low:
        return "Model draft did not give the steps from the help article"
    if action == "handoff" and not re.search(r"\b(person|team|colleague|someone|specialist)\b", low):
        return "Model draft did not say that a person will follow up"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "resolution-rate-replay-gate"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("model") or "language model"


def draft(result: dict, visitor: str = "", chat=gateway) -> dict:
    reason = "No model is configured"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, f"Customer wrote: {result['message']}\nFacts: {facts(result)}", visitor)
            reason = problem(text, result)
            if not reason:
                return {"text": text, "source": f"Model: {label}",
                        "checked": "Checked: amounts and claims match what the agent did"}
        except (OSError, RuntimeError, KeyError, IndexError, TypeError, AttributeError, ValueError):
            reason = "The model did not answer"
    return {"text": f"Thanks for writing. {facts(result)}", "source": "Rule-based reply (no model text used)",
            "checked": reason}

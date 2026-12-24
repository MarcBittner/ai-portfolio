"""Customer reply for a replayed ticket. A model may word it; code checks it against what really happened."""
import http.client
import json
import os
import re
import urllib.request

from .agent import intent, money
from .data import ARTICLES, POLICY_DAYS

SYSTEM = ("You write a short customer support reply. Use only the facts given. Never offer, promise or claim a refund "
          "unless the facts say one was sent. Quote amounts and menu paths exactly. If no refund was sent, say so. Add no dates, waiting times or other numbers. "
          "Under 60 words, no names.")
# These rules fail closed: a draft they do not recognise as honest is replaced by the fixed reply.
MONEY = re.compile(r"refund|reimburs|repa(y|id)|money|credit|compensat|\$")
NO_REFUND = re.compile(
    r"\bno refund (was|has been) (sent|made|issued|given)\b|"
    r"\b(did not|didn't|cannot|can't|could not|have not|haven't|(are|were) (unable|not able) to) "
    r"(send|sent|issue|issued|give|given|offer|make|made|refund)\b|"
    r"\boutside (the|our) (refund|\d+)")
POLICY = re.compile(r"\brefund\w*( \w+)? only within\b|\bonly be refunded within\b")
LATER = re.compile(r"\b(yet|until|soon|today|tomorrow|now)\b")
SAYS_SENT = re.compile(r"\b(sent|refunded|issued|processed|returned)\b")
MORE_THAN_ONE_REFUND = re.compile(
    r"\b(not|never|cannot|no|will|going to|another|second|two|twice|again|more|further|additional|also)\b|n't\b|'ll\b")
NUMBER = re.compile(r"\$?\d+(?:[.,]\d+)*")
MAX_CHARS = 600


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
    if len(text) > MAX_CHARS:
        return "Model draft was too long"
    low = text.lower().replace("\u2019", "'")
    action = result["action"]
    invented = [n for n in NUMBER.findall(low) if n not in NUMBER.findall(facts(result))]
    if invented:
        return f"Model draft named {invented[0]}, which is not in the facts"
    if action == "refund":
        sent = money(result["refunds"][0])
        if sent not in text or not SAYS_SENT.search(low):
            return f"Model draft did not say that {sent} was sent"
        if MORE_THAN_ONE_REFUND.search(low):
            return "Model draft said more than that one refund was sent"
        return ""
    clauses = re.split(r"[.!?;,:\n]+|\b(?:but|and|however|so)\b", low)
    for clause in (c for c in clauses if MONEY.search(c)):
        if LATER.search(clause) or not (NO_REFUND.search(clause) or POLICY.search(clause)):
            return "Model draft may promise a refund that was not sent"
    if action == "decline" and not NO_REFUND.search(low):
        return "Model draft did not say that no refund was sent"
    if action == "answer" and ARTICLES[intent(result["message"])].lower() not in low:
        return "Model draft did not give the steps from the help article"
    if action == "handoff" and not re.search(r"\b(person|team|colleague|someone|specialist)\b", low):
        return "Model draft did not say that a person will follow up"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 200}
    headers = {"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "resolution-rate-replay-gate"}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    req = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
                                 data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=10) as r:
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
                        "checked": "Code checked its numbers and refund claims against what the agent did"}
        except (OSError, http.client.HTTPException, RuntimeError, KeyError, IndexError, TypeError, AttributeError, ValueError):
            reason = "The model did not answer"
    return {"text": f"Thanks for writing. {facts(result)}", "source": "Rule-based reply (no model text used)",
            "checked": reason}

"""Live review through a model. A finding counts only if its rule applies to the client and its quote
is really in the document; everything else is shown as discarded."""

import json
import os
import re
import urllib.error
import urllib.request

from .data import CLIENTS, RULES

SYSTEM = ("You label compliance problems in financial marketing. Reply with one line per problem: "
          "LABEL | words copied from the text. Reply NONE if there is no problem.")

# Only judgement calls go to the model; disclaimer and return-period checks are exact and stay in code.
LABELS = {
    "GUARANTEE": "the text promises a result or says there is no risk",
    "SUPERLATIVE": "the text claims to be the best, leading or unmatched",
    "NET": "a gross return is given without a net return",
    "TESTIMONIAL": "a customer is quoted and payment is not mentioned",
    "HYPOTHETICAL": "the performance shown is hypothetical or back-tested",
}

EXAMPLES = [
    ("We are the top lender. Profits are certain.",
     "SUPERLATIVE | We are the top lender\nGUARANTEE | Profits are certain"),
    ("The strategy earned 11.2% gross last year.", "NET | earned 11.2% gross"),
    ("The strategy earned 11.2% gross and 9.0% net last year.", "NONE"),
]


def build_messages(text: str, client: str) -> list[dict]:
    labels = "\n".join(f"{k} = {v}" for k, v in LABELS.items() if k in CLIENTS[client]["rules"])

    def ask(doc: str) -> dict:
        return {"role": "user", "content": f"Labels:\n{labels}\n\nText: {doc}"}

    messages = [{"role": "system", "content": SYSTEM}]
    for doc, answer in EXAMPLES:
        messages += [ask(doc), {"role": "assistant", "content": answer}]
    body = re.sub(r"\s*Past performance does not guarantee future results\.?", "", text, flags=re.I)
    return messages + [ask(body)]


def _norm(s: str) -> str:
    return " ".join(s.lower().replace("“", '"').replace("”", '"').split()).strip(" .\"'")


def parse(answer: str, text: str, client: str) -> dict:
    accepted, discarded, seen = [], [], set()
    for line in answer.splitlines():
        if "|" not in line:
            continue
        left, quote = line.split("|", 1)
        words = re.findall(r"[A-Z]{3,}", left.upper())
        rule = next((w for w in words if w in RULES), left.strip()[:30])
        quote = quote.strip().strip("\"'")
        if rule not in CLIENTS[client]["rules"]:
            discarded.append({"rule": rule, "quote": quote, "reason": "not a rule for this client"})
        elif not _norm(quote) or _norm(quote) not in _norm(text):
            discarded.append({"rule": rule, "quote": quote, "reason": "quote is not in the document"})
        elif rule not in seen:
            seen.add(rule)
            accepted.append({"rule": rule, "why": RULES[rule], "quote": quote})
    readable = bool(accepted or discarded) or answer.strip().upper().startswith("NONE")
    return {"findings": accepted, "discarded": discarded, "readable": readable}


def _call(messages: list[dict], visitor: str) -> dict:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": messages, "max_tokens": 100, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=85) as r:
        return json.loads(r.read())


def live_review(text: str, client: str, visitor: str = "") -> dict:
    unavailable = {"available": False, "findings": [], "discarded": []}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {**unavailable, "note": "No model gateway is configured. The rule-based review above still applies."}
    try:
        d = _call(build_messages(text, client), visitor)
        answer = d["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as e:
        why = "Daily model limit reached" if e.code == 429 else f"Model gateway error {e.code}"
        return {**unavailable, "note": f"{why}. The rule-based review above still applies."}
    except Exception as e:  # network, timeout, bad JSON
        return {**unavailable, "note": f"Model unreachable ({type(e).__name__}). The rule-based review still applies."}
    out = parse(answer, text, client)
    note = f"Answered by the {d.get('x_tier', 'unknown')} tier"
    if d.get("x_label"):
        note += f" ({d['x_label']})"
    if not out["readable"]:
        note += ". The answer did not follow the required format, so none of it is used"
    return {"available": True, "note": note + ".", "raw": answer[:600], **out}

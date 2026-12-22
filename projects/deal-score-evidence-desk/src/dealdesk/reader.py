"""Finds qualification evidence in call lines. Only a buyer's own words count as evidence."""

import json
import os
import re
import urllib.request

# key: (label, rep field that claims it, cue)
ELEMENTS = {
    "metrics": ("Metrics", "metric", r"\b(cut|reduce|save|from \w+ (days|hours|weeks)|percent|per cluster)\b"),
    "economic_buyer": ("Economic buyer", "economic_buyer", r"\b(i sign|i own the budget|i approve|my budget)\b"),
    "decision_criteria": ("Decision criteria", "decision_criteria", r"\b(must|need to see|we will judge|criteria)\b"),
    "decision_process": ("Decision process", "decision_process",
                         r"\b(steering|review board|architecture board|then it goes)\b"),
    "paper_process": ("Paper process", "paper_process", r"\b(procurement|purchase order|legal|framework agreement)\b"),
    "pain": ("Identified pain", "pain", r"\b(outage|manual|takes us|cannot|drift|licen[cs]e (cost|renewal))\b"),
    "champion": ("Champion", "champion", r"\b(i will (push|take|present)|i'm sponsoring|i will set up)\b"),
    "competition": ("Competition", "competitor", r"\b(also (looking|evaluating)|other vendor|build it ourselves)\b"),
    "why_change": ("Why change", "pain", r"\b(can't keep|have to change|not sustainable)\b"),
    "why_now": ("Why now", "event_date", r"\b(renewal|deadline|by (march|june|september)|end of support)\b"),
    "why_us": ("Why us", "use_case", r"\b(only one that|you were the|unlike the)\b"),
}

NEGATIVE = [
    ("Budget not approved", r"\b(no budget|budget is (frozen|not approved)|next fiscal)\b"),
    ("Buyer is hesitating", r"\b(not sure|on hold|pause|revisit)\b"),
    ("Sponsor leaving or moved", r"\b(leaving|reorg|new cio|moved teams)\b"),
]


def buyer_lines(deal):
    return [ln for call in deal["calls"] for ln in call["lines"] if ln["side"] == "buyer"]


def rules_read(deal):
    found = {}
    for call in deal["calls"]:
        for ln in call["lines"]:
            if ln["side"] != "buyer":
                continue
            for key, (_, _, cue) in ELEMENTS.items():
                if re.search(cue, ln["text"], re.IGNORECASE):
                    found[key] = {"quote": ln["text"], "who": ln["who"], "call": call["title"]}
    return found


def verify(deal, claims):
    """Keep a model's claim only if its quote is verbatim inside something a buyer said."""
    found = {}
    for key, quote in claims.items():
        if key not in ELEMENTS or not isinstance(quote, str) or len(quote.strip()) < 12:
            continue
        for call in deal["calls"]:
            for ln in call["lines"]:
                if ln["side"] == "buyer" and quote.strip().lower() in ln["text"].lower():
                    found[key] = {"quote": ln["text"], "who": ln["who"], "call": call["title"]}
    return found


def model_claims(deal):
    body = {
        "model": os.environ.get("LLM_MODEL", "claude-haiku-4-5"),
        "messages": [
            {"role": "system", "content": "Return only JSON mapping any of these keys to a verbatim buyer quote that "
             "proves it: " + ", ".join(ELEMENTS) + ". Omit keys with no proof."},
            {"role": "user", "content": "\n".join(ln["text"] for ln in buyer_lines(deal))},
        ],
    }
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('LLM_API_KEY', '')}"}
    req = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/chat/completions",
                                 json.dumps(body).encode(), headers)
    with urllib.request.urlopen(req, timeout=20) as res:
        text = json.load(res)["choices"][0]["message"]["content"]
    return json.loads(text[text.find("{"): text.rfind("}") + 1])


def read(deal, ask=None):
    """Returns (evidence, reader name). A model failure falls back to the rules."""
    if ask is None and os.environ.get("LLM_GATEWAY_URL"):
        ask = model_claims
    if ask:
        try:
            return verify(deal, ask(deal)), "model, quotes checked by code"
        except Exception:  # noqa: BLE001
            return rules_read(deal), "rules (model failed)"
    return rules_read(deal), "rules"

"""The hold notice to the provider. A model may word it; code checks every number before it is shown."""

from __future__ import annotations

import json
import os
import re
import urllib.request

SYSTEM = ("You write a short notice from a health plan's payment team to a medical provider saying one claim is held for review. "
          "Under 110 words. Use only the facts given. Quote the claim number and the dollar amount exactly. "
          "Do not accuse anyone of fraud or say the claim is wrong. Ask for the medical record.")


def template(claim: dict) -> str:
    why = "; ".join(claim["edits"]) if claim["edits"] else "It differs from the usual billing pattern"
    return (f"Claim {claim['claim_id']} for {claim['description'].lower()} on {claim['service_date']} "
            f"(${claim['paid']:,.2f}) is held for review before payment.\n\nWhat we are checking: {why}.\n\n"
            "Please send the medical record for this date of service. We will decide once we have read it.\n\nPayment integrity team")


def problem(text: str, claim: dict) -> str:
    amounts = {float(a.replace(",", "")) for a in re.findall(r"\$\s?([\d,]*\d(?:\.\d+)?)", text)}
    if claim["claim_id"] not in text:
        return "The draft left out the claim number"
    if amounts != {round(claim["paid"], 2)}:
        return "The draft's dollar figures did not match the claim"
    if re.search(r"\bfraud|\boverbill|\bupcod", text, re.I):
        return "The draft accused the provider"
    if "record" not in text.lower():
        return "The draft did not ask for the medical record"
    return ""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "user-agent": "claim-payment-error-finder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or "Language model"


def hold_notice(claim: dict, chat=gateway) -> dict:
    prompt = (f"Claim number: {claim['claim_id']}\nService: {claim['description']}\nDate: {claim['service_date']}\n"
              f"Amount: ${claim['paid']:,.2f}\nChecking: {'; '.join(claim['edits']) or 'unusual billing pattern'}")
    why = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt)
            why = problem(text, claim)
            if not why:
                return {"text": text, "source": label, "checked": "Claim number and amount match; asks for the record"}
        except (OSError, RuntimeError, KeyError, ValueError):
            why = "Model unavailable"
    return {"text": template(claim), "source": "Standard wording (no model)", "checked": why}

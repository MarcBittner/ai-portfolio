"""Shared free LLM gateway client. The model only rewords the borrower explanation; code checks every reply."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from .data import LABELS, TENANTS
from .runtime import Run
from .trust import borrower_text, redact

SYSTEM = "You rewrite a lender's message to a loan applicant in warm, plain English. Reply with the message only, under 70 words."
KEYWORDS = {"pay_stub": "pay stub", "drivers_license": "license", "insurance_card": "insurance", "bank_statement": "bank statement", "proof_of_address": "address"}
DECISION_WORDS = re.compile(r"\b(approved|approval|denied|declined|guarantee[d]?|qualif\w+|interest rate)\b", re.I)


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 120) -> tuple[str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise GatewayUnavailable("no gateway configured")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "60"))) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            raise GatewayUnavailable("gateway answered from its offline tier (no model)")
        return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("model", "free model")
    except urllib.error.HTTPError as e:
        raise GatewayUnavailable(f"gateway HTTP {e.code}") from e
    except (urllib.error.URLError, OSError, ValueError, TimeoutError, KeyError) as e:
        raise GatewayUnavailable(type(e).__name__) from e


def validate(text: str, run: Run) -> list[str]:
    facts, low, problems = borrower_text(run), text.lower(), []
    for kind in LABELS:
        word = KEYWORDS[kind]
        if kind in run.outcome["missing"] and word not in low:
            problems.append(f"drops a document that is still needed: {word}")
        if word in low and word not in facts.lower():
            problems.append(f"mentions {word}, which the trace does not support")
    m = DECISION_WORDS.search(text.replace("not a decision", ""))
    if m:
        problems.append(f"says \"{m.group(0)}\": this message is not a credit decision")
    if redact(text) != text:
        problems.append("contains an identifier")
    extra = set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", facts))
    if extra:
        problems.append(f"invents number(s) {', '.join(sorted(extra))}")
    for tid, name in TENANTS.items():
        if tid != run.case["tenant"] and name.split()[0].lower() in low:
            problems.append("names another lender")
    return problems


def rewrite(run: Run, visitor: str = "") -> dict:
    facts = borrower_text(run)
    try:
        text, label = chat(SYSTEM, "Rewrite this. Keep every document name. Add no facts, numbers or promises.\n" + facts, visitor)
    except GatewayUnavailable as e:
        return {"text": facts, "source": f"offline template ({e})", "rejected": [], "model_text": ""}
    problems = validate(text, run)
    if problems:
        return {"text": facts, "source": f"offline template ({label} was rejected by the checks)", "rejected": problems, "model_text": text}
    return {"text": text, "source": label, "rejected": [], "model_text": ""}


def bad_replies(run: Run) -> list[dict]:
    """Fixed bad replies so the validator can be seen working without waiting for a model to misbehave."""
    facts = borrower_text(run)
    samples = [
        ("Promises an outcome", facts + " Good news, you are approved."),
        ("Invents a number", facts + " Your limit will be 25000."),
        ("Leaks an identifier", facts + " We matched SSN 900-55-1037."),
        ("Asks for an extra document", facts + " Please also send a bank statement and proof of insurance and proof of address."),
    ]
    if run.outcome["missing"]:
        samples.append(("Drops what is needed", "Thanks, everything looks fine on our side."))
    return [{"attack": a, "text": t, "problems": validate(t, run)} for a, t in samples]

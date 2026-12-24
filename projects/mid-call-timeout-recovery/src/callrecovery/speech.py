"""The refund line the caller hears. A model may word it; code decides whether it can be spoken."""
import json
import os
import re
import urllib.request

from .engine import AMOUNT

SYSTEM = ("You are a phone agent. Say one or two short sentences to the caller about their refund. "
          f"If it is confirmed, say the refund of {AMOUNT} is on its way. If it is not confirmed, say you cannot "
          "confirm it yet and that they do not need to do anything twice. Never give a date or a time frame.")

CLAIMS_DONE = (r"\b(refunded|processed|issued|completed|successful|went through|gone through|on its way|on the way|"
               r"all set|all done|is done|has been sent|taken care of|credited)\b")
NOT_CONFIRMED = (r"\b(can't|cannot|can ?not|could ?not|couldn't|not yet|haven't|have not|unable to|not able to)\b"
                 r"[^.!?]{0,40}\bconfirm")


def problem(text: str, confirmed: bool) -> str:
    low = text.lower().replace("\u2019", "'")
    if not low.strip() or len(low) > 240:
        return "empty or too long to say on a call"
    if any(a.rstrip(".") not in (AMOUNT, AMOUNT.removesuffix(".00")) for a in re.findall(r"\$\s?\d[\d,.]*", low)):
        return "wrong amount"
    if re.search(r"\b(\d+\s*(business )?(days?|hours?|minutes?|weeks?)|today|tonight|tomorrow|shortly|soon)\b", low):
        return "promises a time"
    if confirmed:
        if re.search(NOT_CONFIRMED, low) or re.search(r"\b(failed|did ?n[o']t|has not|hasn't|unable)\b", low):
            return "denies a confirmed refund"
        return "" if AMOUNT.removesuffix(".00") in low else "leaves out the amount"
    # "I can't confirm it went through" is honest, so the sentence that says so is not read as a claim.
    rest = " ".join(s for s in re.split(r"(?<=[.!?;])\s+|,?\s+\bbut\b", low) if not re.search(NOT_CONFIRMED, s))
    if re.search(CLAIMS_DONE, rest):
        return "claims the refund happened"
    if not re.search(NOT_CONFIRMED, low):
        return "does not say the refund is unconfirmed"
    return ""


def gateway(system: str, prompt: str) -> str:
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 80}).encode(),
        headers={"content-type": "application/json", "user-agent": "mid-call-timeout-recovery"})
    # A caller is waiting, so a slow model counts as a failed one.
    with urllib.request.urlopen(req, timeout=3) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip()


def refund_line(confirmed: bool, default: str) -> tuple[str, str, str]:
    """(spoken text, "model" or "rule", why)"""
    if not os.environ.get("LLM_GATEWAY_URL"):
        return default, "rule", "No model address is set"
    try:
        text = gateway(SYSTEM, f"Refund confirmed: {'yes' if confirmed else 'no'}. Amount: {AMOUNT}.")
        reason = problem(text, confirmed)
    except (OSError, RuntimeError, LookupError, ValueError, TypeError, AttributeError):
        return default, "rule", "Model unavailable"
    if reason:
        return default, "rule", f"Model line rejected: {reason}"
    return text, "model", "Model line passed the check"

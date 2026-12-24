"""The refund line the caller hears. A model may word it; code decides whether it can be spoken."""
import json
import os
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException

from .engine import AMOUNT

WAIT_S = 3.0
pool = ThreadPoolExecutor(8)

SYSTEM = ("You are a phone agent. Say one or two short sentences to the caller about their refund. "
          f"If it is confirmed, say the refund of {AMOUNT} is on its way. If it is not confirmed, say you cannot "
          "confirm it yet and that a person will finish it. Then do not mention the refund, money or card in any other "
          "sentence. Never give a date or a time frame.")

CLAIMS_DONE = (r"\b(refunded|processed|issued|completed|successful|went through|gone through|on its way|on the way|"
               r"all set|all done|is done|has been sent|taken care of|credited|refund|money|card)\b")
TIMES = (r"\b(today|tonight|tomorrow|shortly|soon|immediately|instantly|right away|seconds|minutes?|hours?|days?|weeks?|"
         r"months?|\w+day|january|february|march|april|may|june|july|august|september|october|november|december)\b")
NOT_CONFIRMED = (r"\b(can't|cannot|can ?not|could ?not|couldn't|not yet|haven't|have not|unable to|not able to)\b"
                 r"[^.!?]{0,40}\bconfirm")


def problem(text: str, confirmed: bool) -> str:
    low = text.lower().replace("\u2019", "'")
    if not low.strip() or len(low) > 240:
        return "empty or too long to say on a call"
    if re.search(TIMES, low):
        return "promises a time"
    numbers = [n.rstrip(".,") for n in re.findall(r"\d[\d,.]*|[a-z-]+(?= (?:dollars|bucks)\b)", low)]
    if any(n not in (AMOUNT[1:], AMOUNT[1:].removesuffix(".00")) for n in numbers):
        return "wrong amount"
    if confirmed:
        if re.search(NOT_CONFIRMED, low) or re.search(r"\b(failed|did ?n[o']t|has not|hasn't|unable)\b", low):
            return "denies a confirmed refund"
        return "" if AMOUNT.removesuffix(".00") in low else "leaves out the amount"
    # "I can't confirm it went through" is honest, so the clause that says so is not read as a claim.
    clauses = re.split(r"[.!?;:,\u2014]\s+|\b(?:but|although|because)\b", low)
    rest = " ".join(c for c in clauses if not re.search(NOT_CONFIRMED, c))
    if re.search(CLAIMS_DONE, rest):
        return "claims the refund happened"
    if not re.search(NOT_CONFIRMED, low):
        return "does not say the refund is unconfirmed"
    return ""


def gateway(system: str, prompt: str) -> str:
    # The setting may end in /v1 or not.
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1")
    model = {"model": os.environ["LLM_MODEL"]} if os.environ.get("LLM_MODEL") else {}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 80, **model}).encode(),
        headers={"content-type": "application/json", "user-agent": "mid-call-timeout-recovery"})
    with urllib.request.urlopen(req, timeout=WAIT_S) as r:
        d = json.loads(r.read(100_000))
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip()


def refund_line(confirmed: bool, default: str) -> tuple[str, str, str]:
    """(spoken text, "model" or "rule", why)"""
    if not os.environ.get("LLM_GATEWAY_URL"):
        return default, "rule", "No model is connected"
    try:
        # A caller is waiting, so a slow model counts as a failed one. The socket timeout alone
        # would let an answer that trickles in run on.
        prompt = f"Refund confirmed: {'yes' if confirmed else 'no'}. Amount: {AMOUNT}."
        text = pool.submit(gateway, SYSTEM, prompt).result(timeout=WAIT_S)
        reason = problem(text, confirmed)
    except (OSError, HTTPException, RuntimeError, LookupError, ValueError, TypeError, AttributeError):
        return default, "rule", "Model unavailable"
    if reason:
        return default, "rule", f"Model line rejected: {reason}"
    return text, "model", "Model line passed the check"

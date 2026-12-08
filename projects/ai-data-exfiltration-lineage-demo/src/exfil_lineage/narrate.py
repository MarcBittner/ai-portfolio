"""Buyer-facing explanation. Code decides; the model only phrases, and code checks it."""

import json
import os
import time
import urllib.error
import urllib.request

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "60"))
STEMS = ("block", "warn", "allow")

SYSTEM = (
    "You are a pre-sales security engineer talking to a CISO. In at most three short sentences "
    "explain the decision below in business terms. Use only the facts given. Start with the "
    "decision word. Do not mention any other decision."
)


def facts(case: dict, result: dict) -> str:
    return (
        f"Decision: {result['decision']}. Who: {case['user']} in {case['dept']} on {case['os']}. "
        f"Data: {', '.join(result['labels']) or 'nothing sensitive'}. "
        f"Where it was going: {result['destination']['name']}. Why: {result['reason']}"
    )


def template(case: dict, result: dict) -> str:
    return f"{result['reason']} Event: {case['title']}."


def valid(text: str, decision: str) -> bool:
    low = text.lower()
    if decision not in STEMS:
        return False
    if decision not in low.replace("blocked", "block").replace("warned", "warn").replace(
        "allowed", "allow"
    ):
        return False
    return not any(s in low for s in STEMS if s != decision)


def _ask(prompt: str, visitor: str) -> dict:
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps(
            {"messages": [{"role": "system", "content": SYSTEM},
                          {"role": "user", "content": prompt}], "max_tokens": 110}
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        return json.loads(resp.read().decode())


def _limit(exc: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(exc.read().decode()).get("error", {})
    except (ValueError, OSError):
        return {}


def _why(exc: urllib.error.HTTPError) -> str:
    if exc.code != 429:
        return f"gateway error {exc.code}"
    limit = getattr(exc, "limit", "")
    return "your hourly or daily allowance is used up" if limit in ("hourly", "daily") else (
        "the shared small model is busy right now"
    )


def _ask_with_retry(prompt: str, visitor: str) -> dict:
    try:
        return _ask(prompt, visitor)
    except urllib.error.HTTPError as exc:
        err = _limit(exc)
        exc.limit = err.get("limit", "")
        if exc.code == 429 and exc.limit == "busy":
            time.sleep(min(float(err.get("retry_after", 5)), 10))
            try:
                return _ask(prompt, visitor)
            except urllib.error.HTTPError as again:
                again.limit = _limit(again).get("limit", "")
                raise again from None
        raise


def narrate(case: dict, result: dict, visitor: str = "") -> dict:
    fallback = {"text": template(case, result), "source": "template"}
    if result["decision"] not in STEMS:
        return {**fallback, "label": "Template text: nothing to explain for an out-of-scope event."}
    if not GATEWAY:
        return {**fallback, "label": "Template text: no model gateway configured."}
    try:
        data = _ask_with_retry(facts(case, result), visitor)
    except urllib.error.HTTPError as exc:
        return {**fallback, "label": f"Template text: {_why(exc)}."}
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return {**fallback, "label": "Template text: the model gateway did not answer."}
    tier = data.get("x_tier", "unknown")
    if tier == "offline":
        return {**fallback, "label": "Template text: the gateway answered from its offline tier."}
    text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
    if not valid(text, result["decision"]):
        return {**fallback, "label": "Template text: the model's wording was rejected by the "
                f"decision check (tier {tier})."}
    label = f"Written by {data.get('model', 'a model')} via the shared gateway, tier: {tier}"
    if tier == "fallback":
        label += f" ({data.get('x_label') or 'small CPU model'})"
    return {"text": text, "source": "model", "label": label + ". Wording checked against the decision."}

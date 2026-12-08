"""Reply drafts. Code supplies the verified facts; the model only phrases them, and code checks the wording."""

import json
import os
import re
import time
import urllib.error
import urllib.request

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "60"))
BANNED = ("refund", "credit", "guarantee", "tomorrow", "within ", "eta", "sorry for the outage", "free of charge")

SYSTEM = (
    "You are a support engineer for a speech API. Write a reply to the customer in at most three short "
    "sentences. Use only the facts given. Write every setting exactly as given, like sample_rate=8000. "
    "Do not promise credits, refunds, dates or limits."
)
TEMPLATES = {
    "sample_rate_missing": "Your stream sends raw {encoding} audio without a sample rate, so it decodes to silence.",
    "sample_rate_mismatch": "The sample rate in your request does not match the recording, so words come back garbled.",
    "language_mismatch": "The request asks for a different language than the audio contains, so most words are wrong.",
    "keepalive_missing": "The socket closes after ten seconds of silence because no keepalive is sent.",
    "latency_config": "Interim results or endpointing are set so that the first words arrive late.",
    "model_retired": "The model in your request has been retired.",
    "scope_missing": "The key you are using has no speech-to-text scope.",
    "concurrency_limit": "Your peak concurrent streams went over your plan's limit.",
}


def settings(patch: dict) -> list[str]:
    return [f"{k}={json.dumps(v).strip(chr(34)) if isinstance(v, str) else str(v).lower() if isinstance(v, bool) else v}"
            for k, v in patch.items()]


def facts(a: dict) -> str:
    rep = a["replay"]
    return (f"Cause: {rep['cause']}. What we saw: {rep['original']['message']} "
            f"Change to make: {', '.join(settings(rep['patch']))}. "
            f"We replayed your recorded sample with the change: {rep['after']['message']}")


def template(a: dict) -> str:
    rep = a["replay"]
    cause = rep["cause"]
    head = TEMPLATES[cause].format(encoding=a["ticket"]["request"]["encoding"])
    return (f"{head} Please set {', '.join(settings(rep['patch']))}. "
            f"We replayed your recorded sample with that change and it came back clean.")


def _states(low: str, key: str, value: str) -> bool:
    k = re.escape(key).replace("_", "[_ ]")
    return bool(re.search(rf"{k}\s*(?:=|:|to|of|at|as|is)?\s*[`'\"]?{re.escape(value.lower())}(?!\w)(?!\.\d)", low))


def valid(text: str, a: dict) -> bool:
    low = text.lower()
    if not text or len(text) > 700 or any(b in low for b in BANNED):
        return False
    pairs = (item.split("=", 1) for item in settings(a["replay"]["patch"]))
    return all(_states(low, key, value) for key, value in pairs)


def _ask(prompt: str, visitor: str) -> dict:
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": prompt}], "max_tokens": 110}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        return json.loads(resp.read().decode())


def _err(exc: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(exc.read().decode()).get("error", {})
    except (ValueError, OSError):
        return {}


def _ask_with_retry(prompt: str, visitor: str, attempts: int = 3) -> dict:
    for left in range(attempts - 1, -1, -1):
        try:
            return _ask(prompt, visitor)
        except urllib.error.HTTPError as exc:
            err = _err(exc)
            exc.limit = err.get("limit", "")
            if exc.code != 429 or exc.limit != "busy" or not left:
                raise
            time.sleep(min(float(err.get("retry_after", 5)), 10))
    raise AssertionError("unreachable")


def _why(exc: urllib.error.HTTPError) -> str:
    if exc.code != 429:
        return f"gateway error {exc.code}"
    return "your hourly or daily allowance is used up" if getattr(exc, "limit", "") in ("hourly", "daily") else (
        "the shared small model is busy right now")


def draft(a: dict, use_model: bool, visitor: str = "") -> dict:
    fallback = {"text": template(a), "source": "template"}
    if not a["replay"]["cause"]:
        return {"text": "Nothing to reply with: the request could not be reproduced as a failure.", "source": "none",
                "label": "No draft: a person writes this one."}
    if not use_model:
        return {**fallback, "label": "Template text (model not requested)."}
    if not GATEWAY:
        return {**fallback, "label": "Template text: no model gateway configured."}
    try:
        data = _ask_with_retry(facts(a), visitor)
    except urllib.error.HTTPError as exc:
        return {**fallback, "label": f"Template text: {_why(exc)}."}
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return {**fallback, "label": "Template text: the model gateway did not answer."}
    tier = data.get("x_tier", "unknown")
    if tier == "offline":
        return {**fallback, "label": "Template text: the gateway answered from its offline tier."}
    text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
    if not valid(text, a):
        return {**fallback, "label": f"Template text: the model's wording was rejected by the settings check (tier {tier})."}
    label = f"Written by {data.get('model', 'a model')} via the shared gateway, tier: {tier}"
    if tier == "fallback":
        label += f" ({data.get('x_label') or 'small CPU model'})"
    return {"text": text, "source": "model", "label": label + ". Every setting checked against the verified fix."}

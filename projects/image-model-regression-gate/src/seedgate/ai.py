"""Optional: a language model reads the evidence and names a suspect for each blocked pair.

It only orders the work. cause.find_cause undoes the suspect and runs the gate again.
"""

import http.client
import json
import os
import urllib.request

SYSTEM = (
    "You debug a CI gate for image models. For each blocked pair pick the ONE part of the pull request that most "
    "likely caused the block. Use only part ids from the list. Reply with JSON only: "
    '{"suspects": {"<pair>": "<part id>"}}'
)
PARTS = {
    "attention": "attention computed in half precision (bf16, or fp16 on a T4)",
    "cache": "step cache: every nth sampler step reuses the last denoiser output",
    "decode": "image decoder in half precision (bf16, or fp16 on a T4)",
}
TIMEOUT = 12
# Whatever a gateway does wrong, the rule can still answer.
BAD_REPLY = (
    OSError,
    http.client.HTTPException,
    RuntimeError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    IndexError,
)


def gateway(messages):
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps(
            {"model": os.environ.get("LLM_MODEL", "default"), "messages": messages, "max_tokens": 500}
        ).encode(),
        headers={"content-type": "application/json", "user-agent": "image-model-regression-gate"},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as reply:
        body = json.load(reply)
    if body.get("x_tier") == "offline":
        raise RuntimeError("no model behind the gateway")
    return body["choices"][0]["message"]["content"]


def checked(text, pairs, active):
    """Keep only suspects for pairs that are blocked and parts that are switched on."""
    start, end = text.find("{"), text.rfind("}")
    named = json.loads(text[start : end + 1])["suspects"]
    return {p: named[p] for p in pairs if isinstance(named.get(p), str) and named[p] in active}


def suspects(evidence, active, chat=None):
    """(suspect by pair, who named them). An empty dict means the rule decides."""
    if chat is None and not os.environ.get("LLM_GATEWAY_URL"):
        return {}, "a rule: no language model is connected"
    facts = {"parts": {a: PARTS[a] for a in active}, "blocked_pairs": evidence}
    try:
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(facts)}]
        named = checked((chat or gateway)(messages), evidence, active)
    except BAD_REPLY:
        return {}, "a rule: the language model did not give a usable answer"
    if not named:
        return {}, "a rule: the language model did not give a usable answer"
    return named, "language model" if len(named) == len(evidence) else "language model, and the rule for the rest"

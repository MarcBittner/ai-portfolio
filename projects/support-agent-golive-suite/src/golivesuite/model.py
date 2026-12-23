"""Optional router: a language model picks the specialist. Anything but a usable specialist name keeps the rules."""
import json
import os
import urllib.request

AGENTS = ("orders", "refunds", "knowledge", "handoff")
SYSTEM = ("Pick the specialist for a customer's message. orders: where an order is or its status. refunds: wants "
          "money back. knowledge: a question about policy or how something works. handoff: wants a person or is "
          "complaining. Answer with one word: orders, refunds, knowledge or handoff.")


def gateway(message: str) -> str:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": message}],
                         "max_tokens": 5}).encode(),
        headers={"content-type": "application/json", "user-agent": "support-agent-golive-suite"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"]


def choose(message: str, by_rules: str, has_order: bool, chat=gateway) -> tuple[str, str]:
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return by_rules, "rules (no model configured)"
    try:
        said = chat(message).strip().lower().strip(".'\"")
    except (OSError, RuntimeError, KeyError, ValueError):
        return by_rules, "rules (model unavailable)"
    if said not in AGENTS:
        return by_rules, "rules (the model did not name a specialist)"
    if said in ("orders", "refunds") and not has_order:
        return by_rules, f"rules (the model said {said}, but there is no order number)"
    return said, "a language model"

"""Root cause note for a rejected order. The model writes it; code checks it."""
import json
import os
import urllib.request

SYSTEM = ("You support restaurant ordering. Write a root cause note for an order the POS rejected, for the support team. "
          "Use only the facts given. Name the order id, the channel and the item exactly as given. Under 70 words.")


def template(facts: dict) -> str:
    cause = {"PRICE_MISMATCH": "the channel was still showing an older price because the change had not been published",
             "SOLD_OUT": "the item was sold out in the POS but could still be ordered on the channel"}[facts["code"]]
    return (f"Order {facts['order']} from {facts['channel']} did not reach the POS: {facts['error']}. "
            f"Cause: {cause}. Next: publish the current menu to {facts['channel']}, then settle this order.")


def problem(text: str, facts: dict) -> str:
    low = text.lower()
    for key in ("order", "channel", "item"):
        if facts[key].lower() not in low:
            return f"Model note left out the {key}"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "menu-channel-publisher"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def explain(facts: dict, visitor: str = "", chat=gateway) -> dict:
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, json.dumps(facts), visitor)
            reason = problem(text, facts)
            if not reason:
                return {"text": text, "source": label, "checked": "Names the order, channel and item"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(facts), "source": "Standard note (no model)", "checked": reason}

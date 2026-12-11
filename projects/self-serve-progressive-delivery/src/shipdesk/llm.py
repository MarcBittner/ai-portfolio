"""Plain-language explanation of a stopped rollout through the shared LLM gateway.

The model only words what code already found. Its reply is shown only if it states no number that is not in the
evidence and names something from the log lines; otherwise a template is shown and the label says so.
"""

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You help an engineer whose release was stopped. In at most two short sentences, say the most likely cause "
          "from the log lines and what to check first. Use only what is given. Do not add numbers.")
TIMEOUT = 75


def evidence(view: dict) -> str:
    r = view["rollout"]
    return f"Change: {view['title']} on {view['service']}. Stopped because: {r['reason']}. Logs: " + " | ".join(r["logs"])


def template(view: dict) -> str:
    r = view["rollout"]
    first = r["logs"][0].split("  ", 1)[-1] if r["logs"] else "no log lines"
    return f"Stopped because {r['reason']}. First thing to read: {first}"


def grounded(reply: str, view: dict) -> bool:
    facts = evidence(view)
    log_words = {w.lower() for w in re.findall(r"[A-Za-z_]{5,}", " ".join(view["rollout"]["logs"]))} - {"canary", "stable", "workflow", "designer", "connector", "gateway"}
    said = {w.lower() for w in re.findall(r"[A-Za-z_]{5,}", reply)}
    return 0 < len(reply) <= 600 and set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", facts)) and bool(said & log_words)


def explain(view: dict, visitor: str = "") -> dict:
    def fallback(label):
        return {"text": template(view), "label": label}

    url = os.environ.get("LLM_GATEWAY_URL")
    if not url:
        return fallback("rule-written (no model gateway configured)")
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": evidence(view)}], "max_tokens": 60}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            body = json.loads(resp.read())
        text = body["choices"][0]["message"]["content"].strip()
        tier, label = str(body.get("x_tier", "")), str(body.get("x_label", "") or "model")
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return fallback("rule-written (model gateway busy or unreachable)")
    if tier == "offline" or not text:
        return fallback("rule-written (gateway offline tier)")
    cut = text.rfind(".")
    text = text[: cut + 1] if cut > 20 else text
    if not grounded(text, view):
        return fallback(f"rule-written ({label} replied, but the reply was not backed by the logs)")
    return {"text": text, "label": label}

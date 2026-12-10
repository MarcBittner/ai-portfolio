"""Leadership update through the shared LLM gateway, with a deterministic template.

The model only phrases what code computed. Its reply is shown only if every number in it is in the facts.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You are a head of engineering updating executives on a model launch. Write at most three short sentences: "
          "the decision first, then the reason, then the owning team if one is named. Use only the facts given. Do not add numbers.")
MAX_TOKENS = 90
TIMEOUT = 40


def facts_text(launch: dict) -> str:
    groups: dict[tuple, list] = {}
    for r in launch["platforms"].values():
        if r["verdict"] != "ship":
            groups.setdefault((r["verdict"], r["owner"], r["action"]), []).append(r)
    parts = [f"Decision: {launch['call']}."]
    for (verdict, owner, action), rows in groups.items():
        # the first platform's reason stands for the group; per-platform figures are on the cards
        why = f"{rows[0]['label']}: {rows[0]['why']}" if len(rows) > 1 else rows[0]["why"]
        parts.append(f"{', '.join(r['label'] for r in rows)}: {verdict}. {why} Owner: {owner}. Next: {action}")
    if not groups:
        parts.append("Every platform passed every check.")
    return " ".join(parts)


def grounded(reply: str, facts: str) -> bool:
    nums = lambda t: set(re.findall(r"\d+(?:\.\d+)?", t))  # noqa: E731
    return bool(reply.strip()) and len(reply) <= 700 and nums(reply) <= nums(facts)


def agrees(reply: str, call: str) -> bool:
    low = reply.lower()
    if call == "Do not launch":
        return bool(re.search(r"\b(not launch|no[- ]launch|stop|roll(ing|ed)? ?back|turn(ing|ed)? (it |the new model )?off)", low))
    if call == "Hold the launch":
        return "hold" in low
    if call == "Launch everywhere":
        return "launch" in low and not re.search(r"\b(not|hold|roll ?back)\b", low)
    return "launch" in low and any(w in low for w in ("keep back", "keeping back", "hold", "roll back", "rolling back"))


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def update(launch: dict, visitor: str = "") -> dict:
    facts = facts_text(launch)

    def template(label: str, tier: str = "offline") -> dict:
        return {"text": facts, "tier": tier, "label": label, "from_model": False}

    if not os.environ.get("LLM_GATEWAY_URL"):
        return template("built-in text (no gateway configured)")
    try:
        text, tier, label = _gateway(f"Facts: {facts}", visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return template("model busy or unreachable: built-in text")
    if tier == "offline" or not text:
        return template(label or "gateway offline tier: built-in text")
    cut = text.rfind(".")
    text = text[: cut + 1] if cut > 20 else text
    if not grounded(text, facts):
        return template(f"{label}: reply rejected (a number not in the facts), built-in text shown", tier)
    if not agrees(text, launch["call"]):
        return template(f"{label}: reply rejected (does not state the decision), built-in text shown", tier)
    return {"text": text, "tier": tier, "label": label, "from_model": True}

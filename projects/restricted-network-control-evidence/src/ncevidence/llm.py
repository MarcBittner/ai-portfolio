"""The model words the answer to a reviewer. It is shown only if it adds no number or control id absent from the facts."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You are a platform engineer answering a customer's security reviewer. In at most three short plain sentences, "
          "answer the question using only the facts given. If the status is fail, say plainly that the control is not met. "
          "Do not add numbers, products or control ids that are not in the facts.")
MAX_TOKENS = 110
TIMEOUT = 40


def template(row: dict, env_title: str) -> str:
    if row["result"] == "fail":
        return f"{row['id']} is not met in {env_title}: {'; '.join(row['problems'])}. The deployment is blocked until this is fixed."
    where = ", ".join(sorted({f"{e['file']} line {e['line']}" for e in row["evidence"][:3]}))
    return f"{row['how']} In {env_title} this is met; see {where}."


def facts(row: dict, env_title: str) -> str:
    return json.dumps({"question": row["question"], "environment": env_title, "control": row["id"], "status": row["result"],
                       "how it works": row["how"], "problems": row["problems"]})[:1200]


def grounded(reply: str, facts_text: str, result: str) -> bool:
    tokens = set(re.findall(r"\d+", reply))
    if not reply.strip() or len(reply) > 700 or not tokens <= set(re.findall(r"\d+", facts_text)):
        return False
    admits = re.search(r"\b(not met|not satisfied|fails?|failing|failed|blocked|does not meet)\b", reply, re.I)
    return result != "fail" or bool(admits)


def answer(row: dict, env_title: str, visitor: str = "") -> dict:
    fallback = template(row, env_title)

    def offline(why: str) -> dict:
        return {"text": fallback, "tier": "offline", "label": f"{why}: written by template"}

    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return offline("no model configured")
    text_facts = facts(row, env_title)
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text_facts}],
                         "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            body = json.loads(resp.read())
        text = body["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as err:
        return offline("shared free model is busy" if err.code == 429 else f"model gateway error {err.code}")
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return offline("model gateway unreachable")
    tier, label = str(body.get("x_tier", "")), str(body.get("x_label", ""))
    if tier == "offline" or not text:
        return offline(label or "model offline")
    if not grounded(text, text_facts, row["result"]):
        return offline("model reply rejected (it went beyond the facts)")
    return {"text": text, "tier": tier, "label": label or tier}

"""Asks a model which changes the rule needs. The caller tests the answer; nothing here is trusted."""
import http.client
import json
import os
import re
import urllib.request

from .rule import CHANGES

SYSTEM = ("You widen a static detection rule after a security report. You get the current rule, the changes you may add, and "
          "agent tools that leak but are not flagged. Choose every change needed to flag all of them and no others. "
          'Answer with JSON only: {"changes": [{"id": "<change id>", "why": "<under 20 words, about the code shown>"}]}')


def prompt(rule: frozenset, missed: dict[str, str]) -> str:
    offered = "\n".join(f"- {c.id}: {c.group}, {c.label}. {c.why}" for c in CHANGES if c.id not in rule)
    code = "\n\n".join(f"### {name}\n{source}" for name, source in missed.items())
    return f"Rule now: {', '.join(sorted(rule))}\n\nChanges you may add:\n{offered}\n\nMissed tools:\n{code}"


def gateway(system: str, text: str) -> str:
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": text}], "max_tokens": 700}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    req = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "user-agent": "bounty-bug-sibling-hunt"})
    with urllib.request.urlopen(req, timeout=15) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise OSError("no model available")
    return d["choices"][0]["message"]["content"]


def parse(text: str) -> list[dict]:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    rows = json.loads(m.group(0))["changes"] if m else None
    if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get("id"), str) for r in rows):
        raise ValueError("not a list of changes")
    # The first mention of a change counts, and a missing reason is filled from the list of changes.
    unique = {r["id"]: r for r in reversed(rows)}
    named = dict.fromkeys(r["id"] for r in rows)
    known = {c.id: c.why for c in CHANGES}
    return [{"id": i, "why": str(unique[i].get("why") or known.get(i, ""))[:200]} for i in named]


def propose(rule: frozenset, missed: dict[str, str], chat=None) -> tuple[list[dict], str]:
    """The proposed changes, or an empty list and the reason there are none."""
    if chat is None and not os.environ.get("LLM_GATEWAY_URL"):
        return [], "No model is connected."
    try:
        changes = parse((chat or gateway)(SYSTEM, prompt(rule, missed)))
        return changes, "" if changes else "The model proposed no change."
    except (OSError, http.client.HTTPException):
        return [], "The model could not be reached."
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return [], "The model's answer could not be read."

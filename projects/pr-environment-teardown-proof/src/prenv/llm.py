"""Two model jobs, both checked by code: draft an environment file from plain words, and write the review comment."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from .spec import REGIONS, Spec

TIMEOUT = 70
READ_SYSTEM = 'Find the client name in the request. Reply with JSON only, in exactly this shape: {"engagement":"acme"}'
COMMENT_SYSTEM = ("You are a platform engineer commenting on a pull request in at most three short sentences. "
                  "Say what blocks the merge and how to fix it. Use only the facts given. Do not add numbers.")


def _chat(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str]:
    """Return (reply, label). An empty reply means use the built-in rules."""
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return "", "no model configured: built-in rules"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}
    req = urllib.request.Request(base.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            out = json.loads(resp.read())
        text = out["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as exc:
        return "", f"model {'busy' if exc.code == 429 else 'error'}: built-in rules"
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return "", "model did not answer in time: built-in rules"
    tier, label = str(out.get("x_tier", "")), str(out.get("x_label", ""))
    if tier == "offline" or not text:
        return "", label or "model offline: built-in rules"
    return text, label or tier or "model"


NOT_NAMES = {"a", "an", "the", "new", "our", "client", "engagement", "environment", "this", "that", "with", "in", "eu", "us"}


def read_rules(text: str) -> dict:
    low = text.lower()
    name = ""
    for m in re.finditer(r"(?:for|client|engagement)\s+([a-z][a-z0-9-]{1,20})", low):
        if m.group(1) not in NOT_NAMES:
            name = m.group(1)
            break
    if not name:
        m = re.search(r"(?:for|client|engagement)\s+(?:(?:a|an|the|new|client|engagement)\s+)+([a-z][a-z0-9-]{1,20})", low)
        name = m.group(1) if m and m.group(1) not in NOT_NAMES else "new-client"
    money = re.search(r"\$\s?(\d{1,5})", low)
    us = re.search(r"\b(us|usa|united states|american)\b(?!\s+(know|a|the)\b)", low)
    eu = re.search(r"\b(eu|europe\w*|german\w*|french|gdpr)\b", low)
    return {"engagement": name, "residency": "us" if us and not eu else "eu",
            "external": bool(re.search(r"\b(public|external|internet|client.facing)\b", low)),
            "ai_budget": int(money.group(1)) if money else 150}


def read_request(text: str, visitor: str = "") -> dict:
    got = read_rules(text)
    reply, label = _chat(READ_SYSTEM, text, visitor, 24)
    source = "rules"
    if reply:
        try:
            m = json.loads(reply[reply.index("{"):reply.rindex("}") + 1])
            name = str(m["engagement"]).lower()
            # A name the person never typed is invented, so the rules keep theirs.
            if name in text.lower() and re.fullmatch(r"[a-z][a-z0-9-]{1,20}", name) and name not in NOT_NAMES:
                got["engagement"], source = name, "model"
            else:
                label = f"{label}: name not in your words, built-in rules used"
        except (ValueError, KeyError, TypeError):
            label = f"{label}: reply was not usable, built-in rules used"
    # Residency, exposure and money come from the words themselves: a model must not move a client's data.
    spec = Spec(engagement=got["engagement"], residency=got["residency"], region=REGIONS[got["residency"]],
                edge="external-waf" if got["external"] else "internal", ai_budget=min(got["ai_budget"], 100_000),
                monthly_budget=min(max(900, got["ai_budget"] + 700), 100_000))
    return {"spec": spec.to_dict(), "source": source, "label": label}


def template(results: list[dict]) -> str:
    failed = [g for g in results if not g["passed"]]
    if not failed:
        return f"All {len(results)} gates pass. Merging creates the environment from versioned modules."
    return "Merge is blocked. " + " ".join(f"{g['reason']} Fix: {g['fix']}." for g in failed)


def comment(results: list[dict], visitor: str = "") -> dict:
    fallback = template(results)
    reply, label = _chat(COMMENT_SYSTEM, f"Facts: {fallback}", visitor, 140)
    if not reply:
        return {"text": fallback, "label": label, "source": "rules"}
    blocked = any(not g["passed"] for g in results)
    claims_ok = blocked and re.search(r"\b(approved|looks good|lgtm|safe to merge|all (gates|checks) pass)", reply, re.I)
    if len(reply) > 700 or claims_ok or not set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", fallback)):
        return {"text": fallback, "label": f"{label}: reply rejected by the checks", "source": "rules"}
    return {"text": reply, "label": label, "source": "model"}

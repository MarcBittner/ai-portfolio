"""The two model jobs, both through the shared gateway: read a request into spec fields, and explain a halted rollout.

Neither reply is trusted: fields are validated by spec.merge, and an explanation that states a number absent from the facts is dropped.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

TIMEOUT = 100

EXTRACT_SYSTEM = (
    "Turn a request for a database cluster into JSON. Keys: team, cloud (aws|gcp|azure), area (us|eu|ap), env (dev|staging|prod), "
    "shards, replicas, memory_gb, disk_gb, peak_qps, retention_days, exposure (private|public). "
    "Include only keys the request implies. Reply with the JSON object only."
)
EXPLAIN_SYSTEM = (
    "You are a database platform on-call helper. In at most three short sentences, tell the requesting team why the rollout stopped "
    "and what to do. Use only the facts given and add no numbers."
)


def _call(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return "", "offline", "no gateway configured: deterministic result"
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            body = json.loads(resp.read())
        text = body["choices"][0]["message"]["content"].strip()
        tier, label = str(body.get("x_tier", "")), str(body.get("x_label", ""))
    except urllib.error.HTTPError as exc:
        why = "gateway busy or over its allowance" if exc.code == 429 else f"gateway error {exc.code}"
        return "", "offline", f"{why}: deterministic result"
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, IndexError, OSError, AttributeError):
        return "", "offline", "gateway unreachable: deterministic result"
    if tier == "offline":
        return "", "offline", label or "gateway offline tier: deterministic result"
    return text, tier, label


def parse_json(text: str) -> dict:
    m = re.search(r"\{.*?\}", text, re.S)
    if not m:
        return {}
    try:
        doc = json.loads(m.group(0))
    except ValueError:
        return {}
    return doc if isinstance(doc, dict) else {}


def extract(request: str, visitor: str = "") -> dict:
    text, tier, label = _call(EXTRACT_SYSTEM, request, visitor, 160)
    fields = parse_json(text)
    if tier != "offline" and not fields:
        label = f"{label}: reply was not usable JSON, rules only"
    return {"fields": fields, "tier": tier, "label": label, "raw": text[:600]}


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", facts))


def explain(diagnosis: dict, status: str, visitor: str = "") -> dict:
    facts = json.dumps({"status": status, **diagnosis}, sort_keys=True)
    template = f"Rollout {status}. Cause: {diagnosis['cause']}. {diagnosis['action']}"
    text, tier, label = _call(EXPLAIN_SYSTEM, facts, visitor, 90)
    if tier == "offline" or not text:
        return {"text": template, "tier": "offline", "label": label}
    if not grounded(text, facts):
        return {"text": template, "tier": tier, "label": f"{label}: reply rejected (number not in the facts), template shown"}
    return {"text": text, "tier": tier, "label": label}

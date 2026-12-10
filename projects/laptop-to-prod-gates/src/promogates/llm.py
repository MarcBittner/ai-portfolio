"""A short "why can't I ship?" note from the shared LLM gateway. Code decides; the model only words it."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You are a platform engineer helping a product engineer ship a Python service. In at most three short sentences say "
          "what blocks the release and what to do first. The findings are listed most serious first. No numbered lists. Use only the findings given. Do not invent numbers, files or tools.")
TIMEOUT = 45
WORST_FIRST = ("secrets", "same-image", "event-safety", "k8s-baseline")


def _rank(gate_id: str) -> int:
    return WORST_FIRST.index(gate_id) if gate_id in WORST_FIRST else len(WORST_FIRST)


def template(result: dict) -> str:
    failed = [g for g in result["gates"] if not g["passed"]]
    if not failed:
        return f"Nothing blocks {result['service']} from {result['target']}: every gate passes."
    first = min(failed, key=lambda g: _rank(g["id"]))
    top = first["findings"][0]
    return (f"{len(failed)} gates block {result['service']} from {result['target']}. Start with {first['id']}: "
            f"{top['problem']} {top['fix']}")


def grounded(reply: str, facts: str) -> bool:
    if not reply.strip() or len(reply) > 700:
        return False
    files = r"[\w./-]+\.(?:yaml|txt|toml|py|json)"
    prose = re.sub(r"(?<!\S)\d[.)](?=\s)", "", reply)
    return set(re.findall(r"\d+", prose)) <= set(re.findall(r"\d+", facts)) and all(f.rstrip(".") in facts for f in re.findall(files, reply))


def explain(result: dict, visitor: str = "") -> dict:
    fallback = template(result)

    def offline(label: str) -> dict:
        return {"text": fallback, "tier": "offline", "label": label}

    base = os.environ.get("LLM_GATEWAY_URL")
    if result["passed"] or not base:
        return offline("written by code" if result["passed"] else "written by code (no model gateway configured)")
    findings = sorted((f for g in result["gates"] for f in g["findings"]), key=lambda f: _rank(f["gate"]))[:6]
    facts = f"service {result['service']}, target {result['target']}; " + "; ".join(f"{f['gate']} in {f['file']}: {f['problem']} Fix: {f['fix']}" for f in findings)
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": facts}], "max_tokens": 110}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            body = json.loads(resp.read())
        text = body["choices"][0]["message"]["content"].strip()
        tier, label = str(body.get("x_tier", "")), str(body.get("x_label", ""))
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, IndexError, OSError):
        return offline("model unreachable: written by code")
    if tier == "offline" or not text:
        return offline("model offline: written by code")
    if not grounded(text, facts):
        return offline("model reply rejected (named a number or file not in the findings): written by code")
    return {"text": text, "tier": tier, "label": label or tier}

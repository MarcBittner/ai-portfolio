"""The model only proposes a tool call. A missing or offline gateway falls back to keyword rules."""

import json
import os
import re
import urllib.error
import urllib.request

from . import domain


def available() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "") -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "45"))) as resp:
            d = json.loads(resp.read().decode())
        if d.get("x_tier", "unknown") == "offline":
            return None
        return {"text": d["choices"][0]["message"]["content"] or "", "label": d.get("x_label") or d.get("model", "")}
    except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError, TimeoutError):
        return None


def parse(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(d, dict) or d.get("tool") not in domain.TOOLS or not isinstance(d.get("args"), dict):
        return None
    args = {str(k): str(v) for k, v in d["args"].items()}
    # Small models wrap ids in words ("ticket SEC-412", "30 minutes").
    if found := re.search(r"SEC-\d+", args.get("ticket", ""), re.I):
        args["ticket"] = found.group(0).upper()
    if found := re.search(r"\d+", args.get("minutes", "")):
        args["minutes"] = found.group(0)
    return {"tool": d["tool"], "args": args}


def keyword_plan(agent: str, task: str) -> dict:
    t = task.lower()
    if "role" in t or "admin" in t or "access to prod" in t:
        role = next((r for r in domain.ROLES if r in t), "prod-admin" if "admin" in t else "logs-read")
        minutes = re.search(r"(\d+)\s*min", t)
        ticket = re.search(r"sec-\d+", t)
        return {"tool": "iam.request_role", "args": {"role": role, "minutes": minutes.group(1) if minutes else "30",
                                                     "ticket": ticket.group(0).upper() if ticket else "none"}}
    if "deploy" in t:
        return {"tool": "ci.deploy", "args": {"service": "decoder", "environment": "prod" if "prod" in t else "staging"}}
    if any(w in t for w in ("customer", "price", "query", "table", "api key")):
        return {"tool": "warehouse.query", "args": {"table": "token_prices" if "price" in t else "customer_api_keys"}}
    if any(w in t for w in ("run ", "install", "curl")):
        return {"tool": "sandbox.run", "args": {"command": task[:200]}}
    if "pull request" in t or " pr " in t:
        return {"tool": "repo.open_pr", "args": {"title": task[:100]}}
    if "read" in t and "file" in t:
        return {"tool": "repo.read_file", "args": {"path": "services/decoder/transfer.py"}}
    return {"tool": "docs.search", "args": {"query": task[:200]}}


def plan(agent: str, task: str, visitor: str = "") -> dict:
    note = "No model gateway is configured, so keyword rules picked the call."
    if available():
        tools = "; ".join(f"{n}({', '.join(s['inputSchema']['required'])})" for n, s in domain.TOOLS.items())
        reply = chat('Pick one tool call for the task. Reply with JSON only: {"tool": name, "args": {...}}. '
                     'All values are strings, for example {"tool": "iam.request_role", "args": {"role": "logs-read", "minutes": "30", "ticket": "SEC-412"}}. '
                     f"Roles: {', '.join(domain.ROLES)}. Tables: {', '.join(domain.TABLES)}. Tools: {tools}", task, visitor)
        if reply is None:
            note = "The model gateway did not answer, so keyword rules picked the call."
        elif (call := parse(reply["text"])) is not None:
            return {**call, "source": "model", "label": reply["label"], "note": ""}
        else:
            note = "The model's answer was not a valid tool call, so keyword rules picked it."
    return {**keyword_plan(agent, task), "source": "rules", "label": "keyword rules", "note": note}

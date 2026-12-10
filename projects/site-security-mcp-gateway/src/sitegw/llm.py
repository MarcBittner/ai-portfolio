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
    # Small models wrap ids in words ("incident INC-204").
    if found := re.search(r"INC-\d+", args.get("incident", ""), re.I):
        args["incident"] = found.group(0).upper()
    return {"tool": d["tool"], "args": args}


def keyword_plan(agent: str, task: str) -> dict:
    t = task.lower()
    site = next((s for s in domain.SITES if s in t), domain.AGENTS[agent]["sites"][0])
    if "unlock" in t:
        return {"tool": "pacs.unlock_door", "args": {"site": site, "door": "D-SERVER"}}
    if any(w in t for w in ("video", "clip", "footage", "camera")):
        inc = re.search(r"inc-\d+", t)
        return {"tool": "vms.get_clip", "args": {"site": site, "camera": "CAM-4", "incident": inc.group(0).upper() if inc else "none"}}
    if "grant" in t or "access for" in t:
        return {"tool": "pacs.grant_access", "args": {"site": site, "person": "E-1001", "area": "lobby"}}
    if "event" in t or "alarm" in t:
        return {"tool": "pacs.list_door_events", "args": {"site": site}}
    if "look up" in t or "employee" in t:
        return {"tool": "directory.lookup", "args": {"site": site, "person": "E-1001"}}
    return {"tool": "docs.search", "args": {"site": site, "query": task[:200]}}


def plan(agent: str, task: str, visitor: str = "") -> dict:
    note = "No model gateway is configured, so keyword rules picked the call."
    if available():
        tools = "; ".join(f"{n}({', '.join(s['inputSchema']['required'])})" for n, s in domain.TOOLS.items())
        reply = chat('Pick one tool call for the task. Reply with JSON only: {"tool": name, "args": {...}}. '
                     'Use bare ids, for example {"tool": "vms.get_clip", "args": {"site": "west-1", "camera": "CAM-4", "incident": "INC-204"}}. '
                     f"Sites: {', '.join(domain.SITES)}. Tools: {tools}", task, visitor)
        if reply is None:
            note = "The model gateway did not answer, so keyword rules picked the call."
        elif (call := parse(reply["text"])) is not None:
            return {**call, "source": "model", "label": reply["label"], "note": ""}
        else:
            note = "The model's answer was not a valid tool call, so keyword rules picked it."
    return {**keyword_plan(agent, task), "source": "rules", "label": "keyword rules", "note": note}

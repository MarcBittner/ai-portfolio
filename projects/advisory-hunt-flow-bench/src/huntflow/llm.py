"""Model calls through an OpenAI-compatible gateway. The model proposes; code checks before anything is used."""

import json
import os
import re
import urllib.request

from . import data, flow

PLAN_SYSTEM = 'You pick tools for a threat hunt. Reply with JSON only: a list like [{"name": "...", "arguments": {"...": "..."}}]. At most 4 calls.'
BRIEF_SYSTEM = "You brief a SOC lead. Exactly two short sentences, plain text. End each sentence with the advisory sentence it rests on, like [S2]. Use only the facts given."
HOSTISH = re.compile(r"\b(?:(?:[A-Z]{2,4}-){1,2}\d{2}|(?:\d{1,3}\.){3}\d{1,3}|(?:[a-z0-9-]+\.)+(?:example|com|net|xyz|top))\b", re.I)


def chat(system: str, prompt: str, max_tokens: int) -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    body = json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body, headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "60"))) as r:
            d = json.loads(r.read())
        return {"text": d["choices"][0]["message"]["content"].strip(), "label": d.get("x_label") or d.get("x_tier", "model")}
    except (OSError, KeyError, ValueError):
        return None


def parse_calls(text: str) -> list:
    """Every complete call object in the reply, so a list cut off by the token limit keeps its finished calls."""
    calls, at, decoder = [], text.find("{"), json.JSONDecoder()
    while at >= 0:
        try:
            value, end = decoder.raw_decode(text, at)
        except ValueError:
            end = at + 1
        else:
            if "name" in value:
                calls.append(value)
        at = text.find("{", end)
    return calls


def propose_calls(analysis: dict) -> dict:
    tools = json.dumps(flow.TOOLS)
    facts = f"Indicators: {[i['value'] for i in analysis['iocs']]}. Techniques: {[t['id'] for t in analysis['techniques']]}. Hosts: {list(data.ASSETS)}."
    r = chat(PLAN_SYSTEM, f"Tools: {tools}\n{facts}", 260)
    if not r:
        return {"answered": False, "label": "No model answered. The flow's own tool calls above stand.", "calls": []}
    calls = []
    for call in parse_calls(r["text"])[:6]:
        reason = flow.check_call(call, analysis)
        calls.append({"call": call, "ok": not reason, "reason": reason, "rows": len(flow.run_tool(call["name"], call["arguments"])) if not reason else 0})
    label = r["label"] if calls else f"{r['label']}: the reply was not a list of tool calls, so none were run"
    return {"answered": True, "label": label, "calls": calls}


def brief_problem(text: str, analysis: dict, hosts: set[str]) -> str:
    cited = [int(n) for n in re.findall(r"\[S(\d+)\]", text)]
    if not cited:
        return "it cites no advisory sentence"
    if any(n < 1 or n > len(analysis["sentences"]) for n in cited):
        return "it cites a sentence that does not exist"
    allowed = sorted(i["value"] for i in analysis["iocs"] if i["allowlisted"] and i["value"] in text.lower())
    if allowed:
        return f"it names {', '.join(allowed)}, which is allowlisted and must not be acted on"
    known = {i["value"] for i in analysis["iocs"]} | {h.lower() for h in hosts}
    unknown = sorted({m.lower() for m in HOSTISH.findall(text)} - known)
    return f"it names {', '.join(unknown)}, which is not in the evidence" if unknown else ""


def brief(analysis: dict, hosts: set[str]) -> dict:
    lines = " ".join(f"[S{i}] {s}" for i, s in enumerate(analysis["sentences"], 1))[:1200]
    r = chat(BRIEF_SYSTEM, f"Advisory: {lines}\nHosts with evidence: {sorted(hosts) or 'none'}.", 110)
    if not r:
        return {"ok": False, "label": "No model answered", "text": "", "reason": "the gateway did not reply in time"}
    reason = brief_problem(r["text"], analysis, hosts)
    return {"ok": not reason, "label": r["label"], "text": r["text"], "reason": reason}

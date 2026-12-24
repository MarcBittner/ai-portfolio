"""On-call handover note. Code decides the cause; a model only words it, and a note that strays is dropped."""

import json
import os
import re
import urllib.request

SYSTEM = ("You write a short on-call handover for a system administrator. Use only the facts given. "
          "Three plain sentences. Do not add numbers, causes or steps that are not in the facts.")
RISKY = re.compile(r"\b(disable|skip|bypass|turn off|ignore)\w*", re.IGNORECASE)


def template(facts):
    return (f"{facts['service']} rejected a request with {facts['fault']}. "
            f"Failed check: {facts['failed_check']}. {facts['detail']} Next step: {facts['next_step']}")


def problems(text, facts):
    source = json.dumps(facts)
    found = [f"number {n} is not in the facts" for n in re.findall(r"\d+", text) if n not in source]
    found += [f"suggests '{m.group(0)}'" for m in RISKY.finditer(text)]
    if not text.strip():
        found.append("empty reply")
    return found


def ask(facts, visitor):
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise OSError("no model configured")
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(facts)}],
            "max_tokens": 140}
    req = urllib.request.Request(base + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.loads(r.read())
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label", "model")


def draft(facts, visitor="", model=ask):
    try:
        text, label = model(facts, visitor)
    except (OSError, KeyError, ValueError):
        return {"note": template(facts), "by": "written by code (no model answered)", "rejected": []}
    found = problems(text, facts)
    if found:
        return {"note": template(facts), "by": "written by code (the model draft was rejected)", "rejected": found}
    return {"note": text, "by": label, "rejected": []}

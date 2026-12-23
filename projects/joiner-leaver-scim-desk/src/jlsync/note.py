"""Ticket note for People Ops. A model words it; code checks the facts and falls back to a template."""
import json
import os
import urllib.request

SYSTEM = ("You write a short ticket note from IT to People Ops. Use only the facts given. Name the employee. "
          "If anything failed, name each failed system and say it is not finished. Under 70 words, no greeting, no sign-off.")


def template(who, kind, done, failed):
    text = f"{kind} for {who}: {done} change{'s' if done != 1 else ''} applied."
    if failed:
        return f"{text} Not finished: {', '.join(failed)}. IT will retry; please treat that access as unchanged."
    return f"{text} Nothing is left to do."


def problem(text, who, failed):
    low = text.lower()
    if who.split()[0].lower() not in low:
        return "Model note did not name the employee"
    missing = [s for s in failed if s.lower() not in low]
    if missing:
        return f"Model note left out the failure in {', '.join(missing)}"
    return ""


def gateway(prompt, visitor):
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "joiner-leaver-scim-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def write(who, kind, steps, visitor="", chat=None):
    done = sum(s["ok"] for s in steps)
    failed = sorted({s["label"] for s in steps if not s["ok"]})
    chat = chat or (gateway if os.environ.get("LLM_GATEWAY_URL") else None)
    reason = "No model configured"
    if chat:
        try:
            text, label = chat(f"Employee: {who}\nChange: {kind}\nChanges applied: {done}\nFailed systems: {', '.join(failed) or 'none'}", visitor)
            reason = problem(text, who, failed)
            if not reason:
                return {"text": text, "source": f"Written by {label}; names and failures checked"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(who, kind, done, failed), "source": f"Template ({reason.lower()})"}

"""Outreach drafting. The model writes the note; code checks what it says."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are a technical sourcer writing a first message to one candidate. Quote the title of their work exactly. "
          "Name the open role exactly. Ask for a short call. Invent no pay, company, deadline or fact about them. "
          "No subject line. Under 75 words.")


def problem(text: str, work: str, role: str) -> str:
    low = text.lower()
    if work.lower() not in low:
        return "Model draft did not name their work"
    if role.lower() not in low:
        return "Model draft did not name the role"
    if re.search(r"[$£€]\s?\d|\bsalary\b|\bguarantee", low):
        return "Model draft mentioned pay or a guarantee"
    if len(text.split()) > 110:
        return "Model draft was too long"
    return ""


def template(first: str, work: str, role: str, team: str) -> str:
    opening = f'I read "{work}" and wanted to write to you about it.' if work else "I came across your profile."
    return (f"Hi {first},\n\n{opening} We are hiring a {role} on our {team.lower()} team, and work like this is at "
            "the centre of that role.\n\nWould a 20 minute call be useful? A no is a fine answer too.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "ml-talent-sourcing-desk"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def draft(first: str, work: str, role: str, team: str, visitor: str = "", chat=gateway) -> dict:
    if not work:
        return {"text": template(first, "", role, team), "source": "Template (no model)",
                "checked": "No public work found, so this message is generic. Research them before sending."}
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, f"First name: {first}\nTheir work: {work}\nRole: {role}\nTeam: {team}", visitor)
            reason = problem(text, work, role)
            if not reason:
                return {"text": text, "source": label, "checked": "Names their work and the role, no pay or promises"}
        except (OSError, RuntimeError, KeyError, ValueError, IndexError):
            reason = "Model unavailable"
    return {"text": template(first, work, role, team), "source": "Template (no model)", "checked": reason}

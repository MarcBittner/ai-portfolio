"""The note to the owning team. A model may word it; code checks what it says."""
import json
import os
import re
import urllib.request

SYSTEM = ("You write a short note from a security engineer to the team that owns a cloud finding. "
          "Name the resource exactly, state the severity word and the due date exactly as given, say what the last "
          "scan saw and ask the team to fix it. It is NOT fixed. Invent no other dates, numbers or resources. "
          "Under 90 words.")
RULE_BASED = "Rule-based template"


def problem(text: str, facts: dict) -> str:
    low = text.lower()
    for key in ("resource", "severity", "due"):
        if not re.search(rf"(?<![\w-]){re.escape(facts[key].lower())}(?![\w-])", low):
            return f"Model draft did not state the {'due date' if key == 'due' else key}"
    if any(d != facts["due"] for d in re.findall(r"\d{4}-\d{2}-\d{2}", text)):
        return "Model draft contained a date that is not the due date"
    if re.search(r"\d{12}", text):
        return "Model draft contained an account number"
    if re.search(r"\b(is|are|was|has been|have been)( now| already)? (fixed|resolved|closed|remediated)\b", low):
        return "Model draft claimed the finding was fixed"
    return ""


def template(f: dict) -> str:
    return (f"{f['owner']}: {f['title'].lower()}.\n"
            f"Resource {f['resource']} (account {f['account']}). Severity {f['severity']}, due {f['due']}.\n"
            f"Last scan: {f['evidence']}.\n"
            "Please fix it and reply when deployed. It closes only when a rescan passes, and the due date stays.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "rescan-proven-fix-queue"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "Language model"


def note(f: dict, visitor: str = "", chat=gateway) -> dict:
    # The account number is deliberately left out: the model does not need it.
    prompt = (f"Team: {f['owner']}\nFinding: {f['title']}\nResource: {f['resource']}\nSeverity: {f['severity']}\n"
              f"Due: {f['due']}\nLast scan saw: {f['evidence']}")
    reason = "No model address is set"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt, visitor)
            reason = problem(text, f)
            if not reason:
                return {"text": text, "source": label,
                        "checked": "Resource, severity and due date match the finding. Account number not sent"}
        except (OSError, RuntimeError, KeyError, IndexError, TypeError, AttributeError, ValueError):
            reason = "Model unavailable"
    return {"text": template(f), "source": RULE_BASED, "checked": reason}

"""The note to the owning team. A model may word it; code checks what it says."""
import http.client
import json
import os
import re
import urllib.request

SYSTEM = ("You write a short note from a security engineer to the team that owns a cloud finding. "
          "Name the resource exactly, state the severity word and the due date exactly as given, say what the last "
          "scan saw and ask the team to fix it. It is NOT fixed. Invent no other dates, numbers or resources. "
          "Under 90 words.")
RULE_BASED = "Rule-based template"


# "May" is left out: it is usually the verb, and a day number before it is caught as a new number.
MONTHS = r"january|february|march|april|june|july|august|september|october|november|december"
CLAIM = r"\b(is|are|was|were|been|we|we have|we've|i|i have|i've)( now| already| \w+ly)? (fixed|resolved|closed|remediated)\b"
NOT_A_CLAIM = r"\b(not|once|when|until|after|if|unless|before|whether)\b"


def problem(text: str, facts: dict, given: str) -> str:
    """Why the draft cannot be used, or "" if it can. `given` is everything the model was told."""
    low, told = text.lower(), given.lower()
    for key in ("resource", "severity", "due"):
        if not re.search(rf"(?<![\w-]){re.escape(facts[key].lower())}(?![\w-])", low):
            return f"Model draft did not state the {'due date' if key == 'due' else key}"
    if set(re.findall(r"\d+", low)) - set(re.findall(r"\d+", told)) or re.search(rf"\b({MONTHS})\b", low):
        return "Model draft added a number or date it was not given"
    for word in ("low", "medium", "high", "critical"):
        if word != facts["severity"] and re.search(rf"\b{word}\b", low) and not re.search(rf"\b{word}\b", told):
            return "Model draft named a second severity"
    for sentence in re.split(r"(?<=[.!?])\s+", low):
        claim = re.search(CLAIM, sentence)
        if claim and not re.search(NOT_A_CLAIM, sentence[:claim.end()]):
            return "Model draft claimed the finding was fixed"
    return ""


def template(f: dict) -> str:
    return (f"{f['owner']}: {f['title']}.\n"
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
            reason = problem(text, f, prompt)
            if not reason:
                return {"text": text, "source": label,
                        "checked": "Code checked resource, severity and due date. Account number not sent"}
        except (OSError, http.client.HTTPException, RuntimeError, KeyError, IndexError, TypeError, AttributeError,
                ValueError):
            reason = "Model unavailable"
    return {"text": template(f), "source": RULE_BASED, "checked": reason}

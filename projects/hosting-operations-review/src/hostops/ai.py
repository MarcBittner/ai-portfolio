"""Incident status updates. The model writes the note; code checks what it says."""

import json
import os
import re
import urllib.request

SYSTEM = ("You write a short incident status update for home care agency customers. State the severity, the impact "
          "and the next step keeping the words of the impact and next step. Write two or three plain sentences, never a list or labels. "
          "Do not say it is fixed or resolved. Do not guess a cause or a time. Under 70 words.")


def covers(text: str, fact: str) -> bool:
    words = [w for w in re.findall(r"[a-z]+", fact.lower()) if len(w) > 3 and w not in {"some", "cannot"}]
    return sum(w in text for w in words) >= 0.75 * len(words)


def problem(text: str, incident: dict) -> str:
    low = text.lower()
    if incident["severity"].lower() not in low:
        return "Model draft did not state the severity"
    for key, label in (("impact", "impact"), ("next_step", "next step")):
        if not covers(low, incident[key]):
            return f"Model draft did not state the recorded {label}"
    if re.search(r"^\W*(service|severity|impact|next step)\s*:", low, re.MULTILINE):
        return "Model draft was a list of fields, not a message"
    if re.search(r"\b(resolved|fixed|restored service|back to normal)\b", low):
        return "Model draft claimed the incident is over"
    return ""


def template(incident: dict, service: str) -> str:
    return (f"{incident['severity']} update for {service}, open since {incident['started'].lower()}.\n"
            f"Impact: {incident['impact']}.\nNext step: {incident['next_step']}.\n"
            "We will post again within 30 minutes.")


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "user-agent": "hosting-operations-review"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def status_update(incident: dict, service: str, chat=gateway) -> dict:
    prompt = (f"Write the update. The {service} service has a {incident['severity']} incident. "
              f"The impact is: {incident['impact']}. The next step is: {incident['next_step']}.")
    reason = "No model is configured"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt)
            reason = problem(text, incident)
            if not reason:
                return {"text": text, "source": label,
                        "checked": "Names the severity and uses the words of the recorded impact and next step; no claim of a fix"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(incident, service), "source": "Standard template (no model)", "checked": reason}

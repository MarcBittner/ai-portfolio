"""Partner reply drafting. The model writes the email; code checks what it says."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are a software support specialist writing to an IT provider about their open case. Say what was found "
          "and what happens next, using only the facts given. Ask for their approval before any change. The case is "
          "NOT fixed, so never say it is fixed or resolved. No commands, no promised times. Under 90 words.")


def problem(text: str, device: str) -> str:
    low = text.lower()
    if device.split(" (")[0].lower() not in low:
        return "Model draft did not name the device"
    if re.search(r"\b(is|has been|now|we have|i have)\s+(fixed|resolved|restored)\b", low):
        return "Model draft said the case was fixed"
    if not re.search(r"\b(approv\w*|confirm\w*|permission)\b", low):
        return "Model draft did not ask for approval"
    if re.search(r"\b(get|set|test|start|restart)-[a-z]+\b|netsh |sentinelctl", low):
        return "Model draft put commands in a partner email"
    return ""


def template(c: dict) -> str:
    found = c["diagnosis"]["findings"]
    if not found:
        return (f"Hello,\n\nI have looked at {c['device']} for case {c['id']} and the logs so far do not show a cause. "
                "Could you send the agent log and the system event log from around the time of the fault? "
                "Please confirm a time when I can join a remote session.\n\nThank you")
    steps = "\n".join(f"- {s}" for s in found[0]["fix"])
    return (f"Hello,\n\nAbout case {c['id']} on {c['device']}: {found[0]['title']}. {found[0]['cause']}\n\n"
            f"Proposed next steps:\n{steps}\n\nPlease confirm you approve these before anything is changed.\n\nThank you")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 250}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "endpoint-agent-case-desk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def reply(c: dict, visitor: str = "", chat=gateway) -> dict:
    found = c["diagnosis"]["findings"]
    reason = "Model unavailable"
    if found and (chat is not gateway or os.environ.get("LLM_GATEWAY_URL")):
        prompt = (f"Case: {c['id']}\nDevice: {c['device']}\nProblem reported: {c['subject']}\n"
                  f"Finding: {found[0]['title']}. {found[0]['cause']}\nProposed steps: {'; '.join(found[0]['fix'])}")
        try:
            text, label = chat(SYSTEM, prompt, visitor)
            reason = problem(text, c["device"])
            if not reason:
                return {"text": text, "source": label,
                        "checked": "Names the device, asks for approval, claims no fix"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(c), "source": "Standard template (no model)",
            "checked": reason if found else "No cause found, so the draft asks for evidence"}

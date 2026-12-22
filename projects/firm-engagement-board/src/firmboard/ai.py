"""Client follow-up drafting. The model writes the note; code checks what it says."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are an accountant writing to a client who has NOT yet sent some documents. Ask the client to upload them. "
          "The client has them; you do not, so never say anything is attached or enclosed. "
          "Name every document exactly as given. Invent no dates, fees or facts. Under 70 words.")


def problem(text: str, docs: list[str]) -> str:
    low = text.lower()
    left_out = [d for d in docs if d.lower() not in low]
    if left_out:
        return f"Model draft left out {', '.join(left_out)}"
    if re.search(r"\b(attached|enclosed|attaching)\b|please find", low):
        return "Model draft claimed the documents were attached"
    if not re.search(r"\b(upload|send|share|provide)\b", low):
        return "Model draft did not ask the client to send anything"
    return ""


def template(contact: str, service: str, due: str, docs: list[str], sender: str) -> str:
    lines = "\n".join(f"- {d}" for d in docs)
    return (f"Hi {contact},\n\nTo finish your {service.lower()} (due {due}), we still need:\n{lines}\n\n"
            f"Could you upload these when you have a moment? Thank you,\n{sender}")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "firm-engagement-board"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def follow_up(contact: str, service: str, due: str, docs: list[str], sender: str, visitor: str = "",
              chat=gateway) -> dict:
    prompt = f"Client first name: {contact}\nService: {service}\nDue: {due}\nMissing: {'; '.join(docs)}\nSign as: {sender}"
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt, visitor)
            reason = problem(text, docs)
            if not reason:
                return {"text": text, "source": label,
                        "checked": "Names every missing document and asks the client to send them"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(contact, service, due, docs, sender), "source": "Firm template (no model)",
            "checked": reason}

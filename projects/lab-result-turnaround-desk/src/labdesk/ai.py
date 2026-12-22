"""Patient message drafting. The model sees marker values only, never who the patient is; code checks what it wrote."""
import json
import os
import re
import urllib.request

SYSTEM = ("You write a short portal message from a medical clinic about new lab results. Start with 'Hi there,'. "
          "Name every marker listed under Discuss, exactly as written. Do not diagnose, do not mention any dose, "
          "supplement or medicine, and write no number that is not given. Ask the patient to book a follow-up visit "
          "if anything is listed under Discuss. Under 80 words.")

FORBIDDEN = r"\b(diagnos\w*|you have|prescri\w*|dose|dosage|supplement\w*|medication\w*|start taking|stop taking|mg|iu)\b"


def request_text(panel: str, markers: list[dict]) -> str:
    """Built from marker fields only, so no name, birth date or record number can reach the model."""
    off = [f"- {m['marker']}: {m['value']:g} {m['unit']} ({m['level']})" for m in markers if m["level"] != "in range"]
    return f"Panel: {panel}\nDiscuss:\n" + ("\n".join(off) or "- nothing, every value is in range")


def problem(text: str, prompt: str, markers: list[dict]) -> str:
    low = text.lower()
    missing = [m["marker"] for m in markers if m["level"] != "in range" and m["marker"].lower() not in low]
    if missing:
        return f"Model draft left out {', '.join(missing)}"
    found = re.search(FORBIDDEN, low)
    if found:
        return f"Model draft used '{found.group(0)}', which only a clinician may write"
    invented = set(re.findall(r"\d+(?:\.\d+)?", text)) - set(re.findall(r"\d+(?:\.\d+)?", prompt))
    if invented:
        return f"Model draft added a number that is not in the result ({min(invented)})"
    return ""


def template(panel: str, markers: list[dict]) -> str:
    off = [m["marker"] for m in markers if m["level"] != "in range"]
    body = (f"We would like to talk with you about: {', '.join(off)}. Please book a follow-up visit."
            if off else "Every value is in range. Nothing is needed from you now.")
    return f"Hi there,\n\nYour {panel} results are back and your clinician has reviewed them. {body}"


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "lab-result-turnaround-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def draft(first_name: str, panel: str, markers: list[dict], visitor: str = "", chat=gateway) -> dict:
    prompt = request_text(panel, markers)
    reason = "Model unavailable"
    text = source = checked = ""
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            candidate, label = chat(SYSTEM, prompt, visitor)
            reason = problem(candidate, prompt, markers)
            if not reason:
                text, source = candidate, label
                checked = "Names every flagged marker, gives no diagnosis or dosing, adds no numbers"
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    if not text:
        text, source, checked = template(panel, markers), "Clinic template (no model)", reason
    return {"text": text.replace("Hi there", f"Hi {first_name}", 1), "source": source, "checked": checked,
            "sent_to_model": prompt}

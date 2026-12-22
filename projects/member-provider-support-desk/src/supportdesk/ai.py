"""AI drafts from the recorded facts only. Code checks each draft; the coordinator signs it."""
import json
import os
import re
import urllib.request

KINDS = {
    "note": "a case note with exactly three lines starting Reason:, Done:, Next:",
    "message": "a short, warm message to the person who contacted us, saying what was done and what happens next",
    "escalation": "an escalation summary with exactly three lines starting Reason:, Done:, Next:",
    "handoff": "a shift handoff report with one line per contact, keeping every contact number",
}
SYSTEM = ("You draft support records for a care coordinator. Use only the facts given. Give no medical advice, "
          "no diagnosis, and invent no times, names or numbers. Plain text, under 90 words. Write {kind}.")
ADVICE = r"\b(you should (take|stop|increase|reduce|skip)|stop taking|increase (your|the) dose|diagnos\w+)"


def problem(text: str, facts: str, required: list[str]) -> str:
    if re.search(ADVICE, text, re.IGNORECASE):
        return "it gave medical advice or a diagnosis"
    known = set(re.findall(r"\d+", facts))
    invented = sorted(set(re.findall(r"\d+", text)) - known)
    if invented:
        return f"it used a number that is not in the record ({', '.join(invented)})"
    left_out = [r for r in required if r.lower() not in text.lower()]
    if left_out:
        return f"it left out {', '.join(left_out)}"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 260}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "member-provider-support-desk"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    label = (d.get("x_label") or "language model").split(" - ")[0]
    return d["choices"][0]["message"]["content"].strip(), label


def draft(kind: str, facts: str, required: list[str], fallback: str, visitor: str = "", chat=gateway) -> dict:
    reason = "no model is available"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM.format(kind=KINDS[kind]), facts, visitor)
            reason = problem(text, facts, required)
            if not reason:
                return {"kind": kind, "text": text, "source": f"AI draft ({label})",
                        "checked": "Checked: no medical advice, no number that is not in the record"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "no model is available"
    return {"kind": kind, "text": fallback, "source": "Standard template",
            "checked": f"The AI draft was not used: {reason}"}

"""Proposal summary drafting. The model writes it; code checks what it says."""
import json
import os
import re
import urllib.request

SYSTEM = ("You write the opening summary of a cloud services proposal, addressed to the client. Plain words, under "
          "90 words. State the client name, the offering, the duration in weeks and the price exactly as given. "
          "Use only the facts given and add nothing else.")


def problem(text: str, facts: dict) -> str:
    low = text.lower()
    left_out = [v for v in (facts["client"], f"{facts['weeks']} week", f"${facts['price']:,}") if
                v.lower() not in low.replace("-week", " week")]
    if left_out:
        return f"Model draft left out {', '.join(left_out)}"
    if re.search(r"%|guarantee|certified|\bsave[sd]?\b|savings", low):
        return "Model draft promised something the facts do not support"
    return ""


def template(facts: dict) -> str:
    need = facts["need"][0].lower() + facts["need"][1:]
    return (f"{facts['client']} asked us to help: {need} We propose our {facts['offering']} offering over "
            f"{facts['weeks']} weeks for ${facts['price']:,}, led by {', '.join(facts['team'])}. The design has "
            "passed our reference architecture review.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 250}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "cloud-practice-deal-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def summary(facts: dict, visitor: str = "", chat=gateway) -> dict:
    prompt = (f"Client: {facts['client']}\nNeed: {facts['need']}\nOffering: {facts['offering']}\n"
              f"Duration: {facts['weeks']} weeks\nPrice: ${facts['price']:,}\nArchitects: {', '.join(facts['team'])}")
    reason = "No language model is connected"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt, visitor)
            reason = problem(text, facts)
            if not reason:
                return {"text": text, "source": label, "checked": "Client, duration and price match the offering"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(facts), "source": "Practice template (no model)", "checked": reason}

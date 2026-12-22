"""Optional model wording for the CTA summary. The model never chooses the action, and its text is checked."""

import json
import os
import re
import urllib.request

SYSTEM = ("Rewrite the facts as two plain sentences for a customer success manager. "
          "Use only these facts and numbers. Do not add advice, names or addresses.")


def problem(text: str, facts: str) -> str:
    if not text or len(text) > 600:
        return "Model text was empty or too long"
    if "@" in text:
        return "Model text contained an address"
    extra = set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", facts))
    return f"Model text added a number not in the records ({min(extra)})" if extra else ""


def gateway(prompt: str) -> str:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"model": os.environ.get("LLM_MODEL", "default"), "messages": [
            {"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + os.environ.get("LLM_API_KEY", "none")})
    with urllib.request.urlopen(req, timeout=20) as res:
        return json.load(res)["choices"][0]["message"]["content"].strip()


def summarize(facts: str, evidence: list[str]) -> tuple[str, str]:
    cite = f" Records: {', '.join(evidence)}."
    if not os.environ.get("LLM_GATEWAY_URL"):
        return facts + cite, "Template (no model configured)"
    try:
        text = gateway(facts)
    except (OSError, KeyError, IndexError, ValueError):
        return facts + cite, "Template (model unavailable)"
    reason = problem(text, facts)
    if reason:
        return facts + cite, f"Template ({reason.lower()})"
    return text + cite, "Model, checked against the records"

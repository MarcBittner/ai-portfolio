"""Incident write-up. A model may word the summary; code checks it and keeps every fact from the record."""
import json
import os
import re
import urllib.request

SYSTEM = ("Write a two sentence incident summary for a support team, under 55 words, plain English. "
          "Use only the facts given. Name the service exactly as written. Invent no times, numbers or people.")


def problem(text: str, service: str, facts: str) -> str:
    if service.replace("-", " ") not in text.lower().replace("-", " "):
        return "it did not name the service"
    if set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", facts)):
        return "it used a number that is not in the record"
    if len(text.split()) > 80:
        return "it was too long"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> str:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "platform-escalation-desk"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip()


def summary(alert: dict, applied: str, visitor: str = "", chat=gateway) -> dict:
    facts = (f"Service: {alert['service']}\nProblem: {alert['title']}\nImpact: {alert['impact']}\n"
             f"Cause: {alert['cause']}\nFix: {applied}")
    reason = "no model is configured"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text = chat(SYSTEM, facts, visitor)
            reason = problem(text, alert["service"], facts)
            if not reason:
                return {"text": text, "note": "Summary worded by a language model. Code checked the service name "
                                              "and that it adds no new numbers."}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "the model was unavailable"
    text = f"{alert['service']}: {alert['title']}. {alert['cause']} Fixed: {applied}."
    return {"text": text, "note": f"Plain template used because {reason}."}

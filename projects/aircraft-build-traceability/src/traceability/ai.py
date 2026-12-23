"""NCR write-up drafting. The model words it; code checks it against the record."""
import json
import os
import re
import urllib.request

SYSTEM = ("You write the description field of a nonconformance report for a battery module. State what was measured, "
          "on which serial number and step, and the allowed range, using the numbers exactly as given. Do not propose "
          "a disposition, a cause or a fix. Under 60 words.")


def problem(text: str, serial: str, value: float, lo: float, hi: float) -> str:
    missing = [t for t in (serial, f"{value:g}", f"{lo:g}", f"{hi:g}") if t not in text]
    if missing:
        return f"Model draft left out {', '.join(missing)}"
    if re.search(r"\b(rework|use[- ]as[- ]is|scrap|accept|recommend|root cause|caused by)", text, re.IGNORECASE):
        return "Model draft proposed a disposition or cause, which is the inspector's call"
    return ""


def template(serial: str, step: str, value: float, lo: float, hi: float, by: str) -> str:
    return (f"{serial}, {step}: measured {value:g}, allowed {lo:g} to {hi:g}. "
            f"Recorded by {by}. Step is not signed. Awaiting inspector disposition.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "aircraft-build-traceability"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def describe(serial: str, step: str, value: float, lo: float, hi: float, by: str, visitor: str = "",
             chat=gateway) -> dict:
    prompt = f"Serial: {serial}\nStep: {step}\nMeasured: {value:g}\nAllowed: {lo:g} to {hi:g}\nRecorded by: {by}"
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt, visitor)
            reason = problem(text, serial, value, lo, hi)
            if not reason:
                return {"text": text, "source": label,
                        "checked": "Serial and numbers match the record; no disposition proposed"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(serial, step, value, lo, hi, by), "source": "Plain template (no model)", "checked": reason}

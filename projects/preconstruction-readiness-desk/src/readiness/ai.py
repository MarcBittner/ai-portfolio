"""RFI drafting. The model writes the question; code checks what it says."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are a preconstruction engineer writing a short request for information (RFI) to the design team. "
          "Name the package number exactly. State the problem using only the facts given, then ask one question. "
          "Invent no dates, costs, drawing numbers or people. Under 70 words.")


def problem(text: str, package_id: str, evidence: str) -> str:
    if package_id.lower() not in text.lower():
        return "Model draft left out the package number"
    if "?" not in text:
        return "Model draft asked no question"
    known = set(re.findall(r"\d+(?:\.\d+)?", f"{evidence} {package_id}".replace(",", "")))
    extra = [n for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")) if n not in known]
    if extra:
        return f"Model draft added a number that is not in the facts ({extra[0]})"
    return ""


def template(package_id: str, name: str, standard: str, evidence: str) -> str:
    return (f"RFI for {package_id}, {name}.\n\nOur standard: {standard}. What we found: {evidence.rstrip('.')}.\n\n"
            "Can you confirm the intended design, or issue a revised detail before release?")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 180}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "preconstruction-readiness-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def draft_rfi(package_id: str, name: str, standard: str, evidence: str, visitor: str = "", chat=gateway) -> dict:
    prompt = f"Package: {package_id} {name}\nStandard: {standard}\nProblem: {evidence}"
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt, visitor)
            reason = problem(text, package_id, evidence)
            if not reason:
                return {"text": text, "source": label,
                        "checked": "Names the package, asks a question, adds no new numbers"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(package_id, name, standard, evidence), "source": "House template (no model)",
            "checked": reason}

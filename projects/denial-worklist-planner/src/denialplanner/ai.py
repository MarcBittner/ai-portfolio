"""Reading the payer's free text on a denial.

The gateway speaks the OpenAI chat-completions shape, so any server that serves
/v1/chat/completions can stand in for it.

The reason code on a denial is often generic. The sentence the payer sends with it is not, but it
is free text. A model reads that sentence and names one fix class. Code then checks the answer
against the edits the claim really has: a fix class with no matching open edit is thrown away and
the reason code table decides instead.
"""
import json
import os
import urllib.request

from .fixes import FIX_CLASSES

SYSTEM = (
    "You read one remark a health plan sent with a denied claim and name the single correction a"
    " biller must make. Answer with JSON only: {\"fix_class\": \"...\", \"field\": \"...\","
    " \"why\": \"...\"}. fix_class is exactly one of: "
    + ", ".join(FIX_CLASSES) +
    ". field is the claim field at fault, one of: rendering_npi, coverage_id, prior_auth, lines,"
    " diagnoses. why is at most 15 words. Invent nothing that the remark does not say.")

FIELDS = {"rendering_npi", "coverage_id", "prior_auth", "lines", "diagnoses"}


def gateway(system: str, prompt: str, visitor: str) -> tuple[dict, str]:
    body = json.dumps({
        "model": os.environ.get("LLM_MODEL", "default"),
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "max_tokens": 200, "temperature": 0}).encode()
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", data=body,
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "authorization": "Bearer " + os.environ.get("LLM_GATEWAY_KEY", "none"),
                 "user-agent": "denial-worklist-planner"})
    with urllib.request.urlopen(request, timeout=12) as response:
        payload = json.load(response)
    if payload.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    text = payload["choices"][0]["message"]["content"].strip()
    label = payload.get("x_label") or payload.get("x_tier") or "language model"
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("the reply holds no JSON object")
    return json.loads(text[start:end + 1]), label


def check(said: dict, findings: list[dict]) -> str:
    """Empty when the model's answer survives the claim's own edits, else why it was dropped."""
    fix_class = said.get("fix_class")
    if fix_class not in FIX_CLASSES:
        return f"The model named {fix_class!r}, which is not a fix this tool can make."
    open_classes = {f["fix_class"] for f in findings if f["severity"] == "error"}
    if not open_classes:
        return "The model named a correction but the claim passes every edit, so there is none to make."
    if fix_class not in open_classes:
        return (f"The model named {fix_class!r} and the claim has no open edit of that kind."
                f" Its open edits are {', '.join(sorted(open_classes))}.")
    field = said.get("field")
    if field not in FIELDS:
        return f"The model named the field {field!r}, which is not a field on a claim."
    on_claim = {f["field"].split("[")[0].split(".")[0] for f in findings if f["severity"] == "error"}
    if field not in on_claim:
        return (f"The model named the field {field!r} and the open edits are on"
                f" {', '.join(sorted(on_claim))}.")
    return ""


def from_code_table(code: dict, findings: list[dict]) -> dict:
    """The fallback: the fix class stored against the claim's reason code."""
    fix_class = code["fix_class"]
    open_classes = {f["fix_class"] for f in findings if f["severity"] == "error"}
    if fix_class in open_classes:
        agrees = True
    else:
        agrees = False
        fix_class = min(open_classes) if open_classes else "appeal"
    return {
        "fix_class": fix_class,
        "field": next((f["field"] for f in findings
                       if f["severity"] == "error" and f["fix_class"] == fix_class), ""),
        "why": (f"The table files {code['key']} under \"{FIX_CLASSES[code['fix_class']]['label']}\"."
                if agrees else
                f"The table files {code['key']} under \"{FIX_CLASSES[code['fix_class']]['label']}\","
                f" which no open edit on this claim supports. The open edit decided instead."),
    }


def triage(claim: dict, code: dict, findings: list[dict], visitor: str = "", chat=None) -> dict:
    prompt = (f"Reason code: {claim['carc']}"
              + (f" with remark code {claim['rarc']}" if claim["rarc"] else "")
              + f"\nThe plan wrote: {claim['remark']}")
    reason = "No model gateway is configured."
    if chat is not None or os.environ.get("LLM_GATEWAY_URL"):
        try:
            said, label = (chat or gateway)(SYSTEM, prompt, visitor)
            if not isinstance(said, dict):
                raise TypeError("the reply is not an object")
            reason = check(said, findings)
            if not reason:
                return {"source": label, "accepted": True,
                        "checked": "The model named an open edit of this claim.",
                        "fix_class": said["fix_class"],
                        "fix_label": FIX_CLASSES[said["fix_class"]]["label"],
                        "field": said["field"], "why": str(said.get("why", ""))[:160]}
            reason = "Model answer dropped. " + reason
        except (OSError, RuntimeError, KeyError, ValueError, TypeError) as error:
            reason = f"The model gateway did not answer ({type(error).__name__})."
    out = from_code_table(code, findings)
    out.update({"source": "Reason code table (no model)", "accepted": False, "checked": reason,
                "fix_label": FIX_CLASSES[out["fix_class"]]["label"]})
    return out

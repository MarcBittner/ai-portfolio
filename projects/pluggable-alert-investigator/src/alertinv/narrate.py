"""The model writes the case summary. It is shown only if it cites collected evidence and agrees with the verdict."""

import re

from alertinv import gateway

CITE = re.compile(r"\b(?:idp|edr|aud|box)-\d+\b")
SYSTEM = ("You are a security analyst writing a case summary. Use only the findings given. Write 2 short sentences. "
          "End every sentence with the evidence id it rests on, in square brackets, copied exactly. Do not change the verdict.")


def template(result: dict) -> str:
    cited = [f for f in result["findings"] if f["evidence"]][:3]
    return " ".join(f"{f['claim']} [{f['evidence'][0]}]." for f in cited) or "No evidence was collected."


def check(text: str, result: dict) -> str:
    known = {e["id"] for e in result["timeline"]}
    cited = CITE.findall(text)
    if not cited:
        return "it cites no evidence"
    unknown = sorted(set(cited) - known)
    if unknown:
        return "it cites evidence that does not exist: " + ", ".join(unknown)
    low = text.lower()
    if result["verdict"] == "malicious" and re.search(r"\bbenign\b|false positive|legitimate", low):
        return "it contradicts the verdict"
    if result["verdict"] != "malicious" and re.search(r"\b(malicious|compromised|attacker)\b", low):
        return "it claims more than the verdict does"
    return ""


def draft(result: dict) -> dict:
    return {"text": template(result), "by": "code", "rejected": None}


def summarise(result: dict, visitor: str = "") -> dict:
    fallback = draft(result)
    facts = "\n".join(f"- {f['claim']} [{f['evidence'][0]}]" for f in result["findings"] if f["evidence"])
    if not facts:
        return fallback
    out = gateway.chat(SYSTEM, f"Verdict: {result['verdict']}\nFindings:\n{facts}", 120, visitor)
    if out is None or out.get("tier") == "error":
        return fallback | {"by": "code (no model answered)"}
    why = check(out["text"], result)
    if why:
        return fallback | {"by": "code (the model's text was rejected)", "rejected": {"text": out["text"], "why": why}}
    return {"text": out["text"], "by": f"model, tier {out['tier']}", "rejected": None}

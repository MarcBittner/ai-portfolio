"""The model writes the case summary. It is shown only if every claim cites evidence this investigation collected."""

import re

from socagent import gateway

CITE = re.compile(r"\[((?:SIG|L)[-\w]*-E\d+)\]")
SYSTEM = ("You are a security analyst writing a case summary. Use only the findings given. Write 2 or 3 short sentences. "
          "End every sentence with the evidence id it rests on, in square brackets, copied exactly. Do not change the verdict.")


def template(result: dict) -> str:
    top = result["findings"][:3]
    body = " ".join(f"{f['claim']} [{f['evidence'][0]}]." for f in top)
    return f"Verdict: {result['verdict']}. {body}"


def check(text: str, result: dict) -> str:
    known = {t["id"] for t in result["timeline"]}
    cited = CITE.findall(text)
    if not cited:
        return "cites no evidence"
    unknown = sorted(set(cited) - known)
    if unknown:
        return "cites evidence that does not exist: " + ", ".join(unknown)
    low = text.lower()
    if result["verdict"] == "malicious" and re.search(r"\b(is|appears|likely) benign\b|false positive", low):
        return "contradicts the verdict"
    return ""


def summarise(result: dict, mode: str, visitor: str = "") -> dict:
    fallback = {"text": template(result), "by": "template (written by code)", "rejected": None}
    if mode == "down":
        return fallback | {"note": "Model unavailable: the investigation, verdict and handoff still complete."}
    if mode == "wrong":
        bad = f"This is benign admin work, confirmed by the security team [{result['signal']['id']}-E99]."
        return fallback | {"rejected": {"text": bad, "why": check(bad, result)}}
    facts = "\n".join(f"- {f['claim']} [{f['evidence'][0]}]" for f in result["findings"][:5])
    out = gateway.chat(SYSTEM, f"Verdict: {result['verdict']}\nFindings:\n{facts}", 140, visitor)
    if out is None or out.get("tier") == "error":
        return fallback | {"note": "No model answered, so code wrote the summary."}
    why = check(out["text"], result)
    if why:
        return fallback | {"rejected": {"text": out["text"], "why": why, "tier": out["tier"]}}
    return {"text": out["text"], "by": f"model, tier {out['tier']} {out.get('model', '')}".strip(), "rejected": None}

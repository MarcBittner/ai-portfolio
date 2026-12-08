import re

from socpilot import features, model, rules

SYSTEM = "You are a SOC analyst assistant. Answer with one short sentence, no preamble."
ACTIONS = {rules.MAL: "isolate host and open an incident (analyst approves)", rules.BEN: "close with note", rules.ESC: "queue for analyst review"}


def timeline(alert: dict) -> list[dict]:
    return [{"t": e["t"], "source": e["source"], "text": e["msg"][:160]} for e in alert["events"][:14]]


def reason_text(v: str, facts: list[dict]) -> str:
    top = sorted(facts, key=lambda x: -abs(x["points"]))[:3]
    if not top:
        return "No rule found evidence of an attack."
    return ("Attack: " if v == rules.MAL else "Not an attack: " if v == rules.BEN else "Unclear: ") + "; ".join(x["text"] for x in top) + "."


def narrate(v: str, facts: list[dict], visitor: str) -> dict:
    prompt = f"Verdict {v}. Facts: " + "; ".join(x["text"] for x in facts[:4]) + ". Write one sentence for the case note."
    res = model.chat(SYSTEM, prompt, 60, visitor)
    if res is None:
        return {"used": False, "note": "no gateway configured"}
    if "error" in res:
        return {"used": False, "note": "model unavailable: " + res["error"]}
    text = re.sub(r"\s+", " ", res["text"])[:300]
    wrong = {rules.MAL: r"\b(benign|false positive|harmless)\b", rules.BEN: r"\b(malicious|attack|compromise)", rules.ESC: r"\Z.^"}[v]
    if re.search(wrong, text, re.I):
        return {"used": False, "rejected": text, "tier": res["tier"], "label": res["label"], "note": "model text contradicted the verdict and was dropped"}
    return {"used": True, "text": text, "tier": res["tier"], "model": res["model"], "label": res["label"]}


def triage(alert: dict, use_model: bool = False, visitor: str = "") -> dict:
    f = features.extract(alert)
    total, facts = rules.score(f)
    v = rules.verdict(total, f)
    out = {"id": alert.get("id"), "verdict": v, "score": total, "facts": facts, "features": f, "reason": reason_text(v, facts),
           "action": ACTIONS[v], "timeline": timeline(alert), "missing_inputs": rules.missing(f),
           "baseline": rules.MAL if alert["vendor_severity"] == "high" else rules.BEN}
    if use_model:
        out["model"] = narrate(v, facts, visitor)
    return out

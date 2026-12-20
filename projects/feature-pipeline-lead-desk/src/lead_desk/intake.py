"""Triage a new request: risk and reach by rule; a model may only raise the risk."""

import re

HIGH = ("deadline", "court", "filing", "payment", "fee", "money", "bank", "garnish", "judgment", "sign", "signature")
MED = ("document", "upload", "email", "sms", "export", "personal", "address")
REACH = {"every user": 400000, "all users": 400000, "every state": 300000, "new users": 150000, "spanish": 500000}
ORDER = {"low": 0, "med": 1, "high": 2}


def rule_triage(text: str) -> dict:
    low = text.lower()
    hits = [w for w in HIGH if w in low]
    risk = "high" if hits else ("med" if any(w in low for w in MED) else "low")
    reach, why = 20000, "no reach hint in the text; assumed 20,000"
    m = re.search(r"(\d[\d,]*)\s*(users|people|customers)", low)
    if m:
        reach, why = int(m.group(1).replace(",", "")), "reach stated in the request"
    else:
        for k, v in REACH.items():
            if k in low:
                reach, why = v, f"reach estimated from '{k}'"
                break
    gates = ["written spec", "code review"]
    if risk == "high":
        gates += ["second reviewer", "QA evidence on the real flow"]
    elif risk == "med":
        gates += ["QA evidence on the real flow"]
    return {"risk": risk, "reach": reach, "reach_basis": why, "triggers": hits, "gates": gates}


def merge(rule: dict, model_risk: str | None) -> dict:
    out = dict(rule)
    if model_risk in ORDER and ORDER[model_risk] > ORDER[rule["risk"]]:
        out["risk"] = model_risk
        out["raised_by_model"] = True
        out["gates"] = ["written spec", "code review", "second reviewer", "QA evidence on the real flow"] \
            if model_risk == "high" else ["written spec", "code review", "QA evidence on the real flow"]
    return out

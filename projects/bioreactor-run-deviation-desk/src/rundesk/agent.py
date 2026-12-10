"""The model explains and routes; code checks every row id, number and cause it states."""

from __future__ import annotations

import json
import re

from rundesk import history, llm
from rundesk.detect import CAUSES, LIMITS, NAMES

ROW_ID = re.compile(r"\b(?:BR-\d{4}-\d{3}|LAB-\d{4}-\d{2})\b")
NUMBER = re.compile(r"(?<![A-Za-z\d.])\d+(?:\.\d+)?")

EXPLAIN_SYSTEM = (
    "You explain a bioreactor deviation to a scientist. Reply with JSON only, in this shape: "
    '{"cause": "<cause key>", "explanation": "<one or two short sentences>", "rows": ["<full row id>"]}. '
    "Pick the cause key the rows support. Copy row ids exactly. Use no number that is not in the data."
)
HINTS = {
    "do": "Normal stirrer speed is about 180 rpm. If agitation is far below that, the cause is agitation_drop.",
    "temp": "Temperature held away from setpoint by a changing amount means jacket_control_fault.",
    "glucose": "Glucose far below the limit means feed_not_delivered.",
    "ph": "A reading that repeats exactly means probe_fault.",
}
ASK_SYSTEM = (
    "Turn the question about past bioreactor runs into a filter. Reply with JSON only: "
    '{"signal": "temp"|"ph"|"do"|"glucose", "kind": "low"|"high"|"flat"}. do means dissolved oxygen.'
)


def template(a: dict) -> str:
    where = f"from hour {a['start_hour']:g} to hour {a['end_hour']:g} of run {a['run']}"
    if a["kind"] == "flat":
        head = f"{NAMES[a['signal']]} read exactly {a['value']:g} for {a['samples']} samples {where}"
    else:
        side = "below" if a["kind"] == "low" else "above"
        head = f"{NAMES[a['signal']]} was {side} the limit of {a['limit']:g} {a['unit']} {where}, reaching {a['value']:g}"
    return f"{head}. Most likely: {CAUSES[a['cause']]}."


def check(a: dict, answer: object) -> list[str]:
    """Reasons to reject a model explanation; empty means it is supported."""
    if not isinstance(answer, dict) or not isinstance(answer.get("explanation"), str) or not isinstance(answer.get("rows"), list):
        return ["answer is not in the required shape"]
    problems = []
    shown = {e["row"] for e in a["evidence"]}
    text = answer["explanation"]
    cited = {str(r) for r in answer["rows"]} | set(ROW_ID.findall(text))
    if not cited:
        problems.append("cites no source row")
    if cited - shown:
        problems.append("cites rows it was not given: " + ", ".join(sorted(cited - shown))[:120])
    if answer.get("cause") != a["cause"]:
        problems.append(f"names cause {str(answer.get('cause'))[:40]!r}; the rows support {a['cause']!r}")
    allowed = {float(v) for e in a["evidence"] for v in e.values() if isinstance(v, int | float)}
    allowed |= {float(v) for v in (a["start_hour"], a["end_hour"], a["caught_hour"], a["value"], a["samples"], a["limit"]) if v is not None}
    allowed |= {float(v) for v in LIMITS[a["signal"]][:2] if v is not None}
    stripped = ROW_ID.sub(" ", text).replace(a["run"], " ")
    invented = [n for n in NUMBER.findall(stripped) if float(n) not in allowed]
    if invented:
        problems.append("states numbers that are not in the data: " + ", ".join(invented[:5]))
    return problems


def explain(a: dict, visitor: str) -> dict:
    facts = {k: a[k] for k in ("run", "signal", "kind", "start_hour", "end_hour", "value", "unit", "limit")}
    causes = {k: v for k, v in CAUSES.items() if k != "unknown"}
    prompt = "\n".join([f"Alert: {json.dumps(facts)}", f"Hint: {HINTS[a['signal']]}", f"Cause keys: {json.dumps(causes)}",
                        f"Source rows: {json.dumps(a['evidence'])}"])
    reply = llm.ask(EXPLAIN_SYSTEM, prompt, visitor, 220)
    out = {"alert": a["id"], "evidence": a["evidence"], "tier": reply["tier"], "label": reply["label"]}
    if reply["tier"] == "offline":
        return {**out, "source": "rules", "text": template(a), "rejected": []}
    problems = check(a, reply["data"])
    if problems:
        return {**out, "source": "rules", "text": template(a), "rejected": problems,
                "model_text": str((reply["data"] or {}).get("explanation", ""))[:400]}
    return {**out, "source": "model", "text": reply["data"]["explanation"], "rejected": []}


def keyword_filter(question: str) -> dict | None:
    q = question.lower()
    signal = next((s for s, words in (("do", ("oxygen", " do ", "stirr", "agitat")), ("temp", ("temp", "hot", "warm", "heat")),
                                      ("glucose", ("glucose", "feed", "sugar")), ("ph", ("ph", "acid")))
                   if any(w in f" {q} " for w in words)), None)
    if signal is None:
        return None
    if any(w in q for w in ("stuck", "flat", "frozen", "probe")):
        return {"signal": signal, "kind": "flat"}
    return {"signal": signal, "kind": "high" if any(w in q for w in ("high", "above", "hot", "spike", "over")) else "low"}


def valid_filter(f: object) -> bool:
    return isinstance(f, dict) and f.get("signal") in LIMITS and f.get("kind") in ("low", "high", "flat")


def ask_history(question: str, visitor: str) -> dict:
    reply = llm.ask(ASK_SYSTEM, question, visitor, 40)
    rules = keyword_filter(question)
    model = reply["data"] if valid_filter(reply["data"]) else None
    if rules and model and (model["signal"], model["kind"]) != (rules["signal"], rules["kind"]):
        chosen, source = rules, "rules (the model chose a filter the question does not say)"
    elif model and rules:
        chosen, source = model, "model, confirmed by the words in the question"
    elif rules:
        chosen, source = rules, "rules"
    else:
        return {"filter": None, "matches": [], "label": reply["label"],
                "answer": "I can only search temperature, pH, dissolved oxygen and glucose. I will not guess at anything else."}
    chosen = {"signal": chosen["signal"], "kind": chosen["kind"]}
    matches = history.search(**chosen)
    found = ", ".join(sorted({m["run"] for m in matches})) or "no run"
    name = "pH" if chosen["signal"] == "ph" else NAMES[chosen["signal"]]
    state = "stuck" if chosen["kind"] == "flat" else chosen["kind"]
    return {"filter": chosen, "source": source, "label": reply["label"], "matches": matches,
            "answer": f"{name} {state}: found in {found}."}

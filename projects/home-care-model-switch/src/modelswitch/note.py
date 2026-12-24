"""The note to the clinical council. The model may only word it; the calls and the figures are checked against the rules."""
import http.client
import json
import os
import re
import urllib.request

CALLS = {"switch": "Switch to the new model", "read": "Stay on the live model, keep reading",
         "keep": "Stay on the live model", "person": "Hand to a nurse"}
SYSTEM = (
    "You write for the clinical council of a home health and hospice software company. You get decisions that are already "
    "made, with the facts behind them. Reword them so a busy nurse leader understands. Change no decision and use only "
    "numbers from the facts of that group, written as digits. Do not call anything safe, proven or guaranteed. "
    'Answer with JSON only: {"opening": "two sentences without any number", '
    '"groups": [{"id": "G1", "call": "the call exactly as given", "why": "one or two short sentences"}]}. '
    "Keep the order and include every group.")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
WORDS = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozens?|hundreds?|thousands?|half|"
                   r"twice|double|third|quarter)\b", re.IGNORECASE)
CLAIMS = re.compile(r"\b(safe|safer|safely|proven|guarantee\w*|no risk|risk-free)\b", re.IGNORECASE)


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUMBER.findall(text)}


def facts(board: dict) -> list[dict]:
    return [{"id": f"G{i}", "task": g["task"], "group": g["group"], "call": g["call"], "facts": g["reason"]}
            for i, g in enumerate(board["groups"], 1)]


def problem(answer: object, given: list[dict]) -> str:
    """Why this answer may not be shown, or an empty string."""
    if not isinstance(answer, dict) or not isinstance(answer.get("opening"), str) or not isinstance(answer.get("groups"), list):
        return "it was not in the agreed form"
    groups = answer["groups"]
    if not all(isinstance(g, dict) and isinstance(g.get("why"), str) and g["why"].strip() for g in groups):
        return "it was not in the agreed form"
    if [g.get("id") for g in groups] != [f["id"] for f in given]:
        return "it left out or invented a patient group"
    for g, f in zip(groups, given, strict=True):
        if g.get("call") != f["call"]:
            return f"it changed the call for {f['group']}"
        extra = numbers(g["why"]) - numbers(f["facts"])
        if extra or WORDS.search(g["why"]):
            return f"it used a figure for {f['group']} that is not in the facts"
    if numbers(answer["opening"]) or WORDS.search(answer["opening"]):
        return "it put a figure in the opening"
    if CLAIMS.search(" ".join([answer["opening"], *(g["why"] for g in groups)])):
        return "it promised more than reading can show"
    if len(answer["opening"]) > 600 or any(len(g["why"]) > 500 for g in groups):
        return "it was too long"
    return ""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    headers = {"content-type": "application/json", "user-agent": "home-care-model-switch"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    body = {"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 1500,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    req = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
                                 data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], str(d.get("x_label") or d.get("model") or "language model")


def _read(text: str) -> object:
    try:
        return json.loads(text[text.find("{"):text.rfind("}") + 1])
    except ValueError:
        return None


def _render(opening: str, given: list[dict], why: list[str]) -> str:
    parts = [opening.strip()]
    for call, title in CALLS.items():
        rows = [f"- {f['task']}, {f['group']}: {w.strip()}" for f, w in zip(given, why, strict=True) if f["call"] == call]
        if rows:
            parts.append(f"{title}\n" + "\n".join(rows))
    return "\n\n".join(parts)


def write(board: dict, chat=gateway) -> dict:
    given = facts(board)
    why = "no model is connected"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, json.dumps(given, ensure_ascii=False))
        except (OSError, http.client.HTTPException, RuntimeError, KeyError, IndexError, TypeError, AttributeError, ValueError):
            text, label = None, ""
        if not text:
            why = "the model did not answer"
        else:
            answer = _read(str(text))
            fault = problem(answer, given)
            if not fault:
                return {"text": _render(answer["opening"], given, [g["why"] for g in answer["groups"]]), "source": "model",
                        "label": f"Worded by {label}. Code checked that each call is unchanged and each figure is in that group's facts. Read it before you send it."}
            why = f"the model's draft was refused because {fault}"
    opening = ("This week's calls on which patient groups the cheaper models may serve. "
               "Each group was decided on its own test cases, not on the average.")
    return {"text": _render(opening, given, [f["facts"] for f in given]), "source": "rules",
            "label": f"Written by fixed rules: {why}."}

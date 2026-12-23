import json
import os
import re
import urllib.request

SYSTEM = ("You write short notices from an engineering director to partner teams about a delivery date. "
          "Plain words, under 90 words. State the work by its exact name, the old week, the new week and the reason. "
          "Do not apologise at length and do not claim anything has shipped.")


def problem(text: str, title: str, old: int, new: int) -> str:
    low = text.lower()
    if re.search(r"^\W*(work|purpose|old date|new date|reason):", low, re.MULTILINE) and "old date" in low:
        return "Draft repeated the request instead of writing a notice"
    if title.lower() not in low:
        return "Draft did not name the work"
    weeks = set(re.findall(r"week\s+(\d+)", low))
    if not {str(old), str(new)} <= weeks:
        return "Draft did not state both weeks"
    if weeks - {str(old), str(new)}:
        return "Draft stated a week that is not on the board"
    if re.search(r"\b(has|have|already) (been )?(shipped|delivered|launched|released)\b", low):
        return "Draft claimed something had shipped"
    return ""


def template(title: str, outcome: str, old: int, new: int, reason: str) -> str:
    return (f"Partner teams,\n\n{title} moves from week {old} to week {new}. Reason: {reason}.\n"
            f"What it is for: {outcome.lower()}.\nTell me by Friday if week {new} breaks a plan of yours.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "delivery-commitment-board"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def notice(title: str, outcome: str, old: int, new: int, reason: str, visitor: str = "", chat=gateway) -> dict:
    prompt = (f"Write the notice to the partner teams now. The work called \"{title}\" moves from week {old} to week {new}. "
              f"Why it moves: {reason}. What it is for: {outcome}.")
    why = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, prompt, visitor)
            why = problem(text, title, old, new)
            if not why:
                return {"text": text, "source": label, "checked": "Names the work and states both weeks"}
        except (OSError, RuntimeError, KeyError, ValueError):
            why = "Model unavailable"
    return {"text": template(title, outcome, old, new, reason), "source": "Standard template (no model)",
            "checked": why}

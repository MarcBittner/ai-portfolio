"""1:1 preparation. Code writes what happened; the model only suggests questions, and code checks them."""
import json
import os
import re
import urllib.request

SYSTEM = ("You help an engineering manager prepare a private 1:1. Using only the facts given, write three short, open "
          "questions the manager can ask this engineer, one per line. Every line is a question ending in '?'. "
          "Ask about blockers, workload and growth. Do not rate or judge the person. Invent nothing.")
VERDICT = re.compile(r"\b(underperform\w*|low performer|rating|rated|promot\w*|PIP|performance plan|terminat\w*|"
                     r"fired?|weak|poor|lazy|fail\w*)\b", re.IGNORECASE)
NIGHTS_WORTH_ASKING = 3


def facts_text(f: dict) -> str:
    lines = [f"Engineer: {f['name']} ({f['level']})",
             f"Pages in the last 4 weeks: {f['pages']}, of which at night: {f['night_pages']}",
             "Outages this engineer led the response to: " + ("; ".join(f["incidents"]) or "none"),
             "Open actions: " + ("; ".join(f["open"]) or "none"),
             "Overdue actions: " + ("; ".join(f["overdue"]) or "none"),
             "Finished actions: " + ("; ".join(f["finished"]) or "none"),
             "Growth goals: " + ("; ".join(f["goals"]) or "none")]
    return "\n".join(lines)


def questions(draft: str) -> list[str]:
    lines = (re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip() for line in draft.splitlines())
    return [line.rstrip("? ") + "?" for line in lines if line.endswith("?")][:3]


def problem(asked: list[str], f: dict) -> str:
    if len(asked) < 2:
        return "Model did not return questions"
    text = " ".join(asked)
    invented = sorted(set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", facts_text(f))) - {"1"})
    if invented:
        return f"Model used numbers that are not in the record: {', '.join(invented)}"
    judged = VERDICT.search(text)
    if judged:
        return f"Model judged the person ('{judged.group(0)}')"
    return ""


def record_questions(f: dict) -> list[str]:
    out = []
    if f["night_pages"] >= NIGHTS_WORTH_ASKING:
        out.append(f"You took {f['night_pages']} night pages in 4 weeks. What should we move off you first?")
    out += [f"What is blocking '{a}'?" for a in f["overdue"]]
    if f["goals"]:
        out.append(f"What would move '{f['goals'][0]}' forward this month?")
    return out or ["What would make next week easier?", "Which skill do you want to build next?"]


def notes_text(f: dict, asked: list[str]) -> str:
    done = [f"Finished: {a}" for a in f["finished"]] + [f"Led the response: {i}" for i in f["incidents"]]
    return "\n".join([
        f"1:1 with {f['name']}",
        "", "From the record:",
        *[f"- {line}" for line in done or ["No closed actions or incidents led in the last 4 weeks"]],
        f"- Night pages: {f['night_pages']}",
        *[f"- Overdue: {a}" for a in f["overdue"]],
        "", "Ask:", *[f"- {q}" for q in asked],
        "", "Next step: " + (f["goals"][0] if f["goals"] else "agree one growth goal together")])


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "devops-manager-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def prepare(f: dict, visitor: str = "", chat=gateway) -> dict:
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            draft, label = chat(SYSTEM, facts_text(f), visitor)
            asked = questions(draft)
            reason = problem(asked, f)
            if not reason:
                return {"text": notes_text(f, asked), "source": f"Questions by {label}",
                        "checked": "Facts come from the record; questions add no new numbers and no verdicts"}
        except (OSError, RuntimeError, KeyError, ValueError, TypeError):
            reason = "Model unavailable"
    return {"text": notes_text(f, record_questions(f)), "source": "Questions built from the record (no model)",
            "checked": reason}

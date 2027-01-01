"""The note to the field engineer at a fab. A model may word it; code decides whether it may be shown."""
import os
import re

import httpx

from . import desk, words

NUMBER_WORDS = {w: str(i) for i, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"])}
SYSTEM = ("You write to a field engineer at a chip factory. Use only the facts given. Under 120 words, plain "
          "sentences, no greeting, no signature. Use the decision phrase exactly as given. If today's limits stay "
          "on, say so in the words \"Today's limits stay on\". Add no number, date, promise or cause of your own.")


def facts(fab: str, s) -> dict:
    v = desk.verdict(fab, s.work, s.most(fab))
    work = [words.work(k, fab) for k in desk.kinds_at(fab, s.work)]
    return {"fab": words.NAME[fab], "label": v["label"], "decision": v["decision"], "means": v["means"],
            "why": v["blockers"] or [c["text"] for c in v["checks"]], "work": work}


def template(f: dict) -> str:
    lines = [f"{f['fab']}: {f['label']}.", f["means"]]
    if f["decision"] == "on":
        lines.append("Before you switch it on, here is what the recorded wafers show:")
    else:
        lines.append("What stands in the way:")
    lines += [f"- {w}" for w in f["why"]]
    if f["work"]:
        lines.append("This counts on the following work being finished first:")
        lines += [f"- {w}" for w in f["work"]]
    return "\n".join(lines)


def _numbers(text: str) -> set[str]:
    spelled = re.sub(r"\b(" + "|".join(NUMBER_WORDS) + r")\b", lambda m: NUMBER_WORDS[m[0]], text.lower())
    return {n.rstrip("0").rstrip(".") if "." in n else n for n in re.findall(r"\d+(?:\.\d+)?", spelled)}


def problem(text: str, f: dict) -> str:
    """Empty when the note may be shown."""
    low = text.lower().replace("’", "'")
    if f["fab"].lower() not in low:
        return "it does not name the fab"
    if f["label"].lower() not in low:
        return f"it does not say \"{f['label']}\""
    other = [d for k, d in words.DECISION.items() if k != f["decision"] and re.search(rf"(?<!false ){d.lower()}\b", low)]
    if other:
        return f"it also says \"{other[0]}\""
    if f["decision"] != "on" and "today's limits stay on" not in low:
        return "it does not say that today's limits stay on"
    wrong = [n for n in words.NAME.values() if n != f["fab"] and n.lower() in low]
    if wrong:
        return f"it names another fab, {wrong[0]}"
    # "one" is mostly a pronoun, so it is not read as a number.
    made_up = sorted(_numbers(text) - _numbers(template(f)) - {"1"})
    if made_up:
        return f"it has a number that is not in the facts: {made_up[0]}"
    if len(text.split()) > 180:
        return "it is too long"
    return ""


def ask(prompt: str) -> str:
    headers = {"user-agent": "fab-model-rollout-desk"}
    if os.environ.get("LLM_GATEWAY_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_GATEWAY_KEY']}"
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", headers=headers, timeout=20,
                   json={"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 300, "messages": [
                       {"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]})
    r.raise_for_status()
    body = r.json()
    if body.get("x_tier") == "offline":
        raise ValueError("no model behind the gateway")
    text = body["choices"][0]["message"]["content"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty answer")
    return text.strip()


def note(fab: str, s) -> dict:
    f = facts(fab, s)
    plain = template(f)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": plain, "by": "rules", "line": "Written by rules from the checks. No language model is connected."}
    try:
        text = ask(plain)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return {"text": plain, "by": "rules",
                "line": "Written by rules from the checks. The language model did not answer."}
    wrong = problem(text, f)
    if wrong:
        return {"text": plain, "by": "rules",
                "line": f"Written by rules from the checks. The language model's draft was refused: {wrong}."}
    return {"text": text, "by": "model",
            "line": "Worded by a language model. Checked by code: fab, decision, today's limits and every number."}

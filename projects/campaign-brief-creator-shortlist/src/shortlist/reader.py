"""Turns brief text into conditions: a recorded model answer, a live model, or plain rules. Code checks all."""

import json
import os
import re
import urllib.request
from pathlib import Path

from pydantic import ValidationError

from .conditions import LEAVE_OUT, MAX_LOOKING, Conditions

HERE = Path(__file__).parent
COUNTRY_WORDS = {
    "US": r"\b(United States|USA|US|U\.S\.|America)(?!\w)",
    "GB": r"\b(United Kingdom|UK|Britain|British)\b",
    "CA": r"\bCanad(a|ian)\b",
    "AU": r"\bAustralian?\b",
    "DE": r"\bGerman(y)?\b",
}
TOPIC_WORDS = {
    "Running": r"run(ning|ner|ners|s)?|jog\w*|marathon|5k|trail",
    "Cooking": r"cook\w*|recipe|food|meal|dinner|kitchen|vegan|fryer|cheese|grocer",
    "Skincare": r"skin\w*|face|spf|serum|moisturi\w*|acne|sunscreen|cream",
    "Money": r"money|budget\w*ing|invest\w*|debt|saving\w*|loan|invoic\w*|bank",
    "Gaming": r"gam(e|es|ing|er|ers)|console|shooter|pc|headset",
    "Home and garden": r"plant\w*|garden\w*|grow\w*|diy|renovat\w*|drill|house|flat|home",
    "Parenting": r"parent\w*|bab(y|ies)|toddler\w*|child\w*|kid\w*|school",
    "Travel": r"travel\w*|camp(ing)?|hotel|backpack\w*|trip|holiday|van|tent",
}
RIVAL_WORDS = {
    "running shoes": r"shoe", "meal kits": r"meal kit", "skincare": r"skin\s?care",
    "money apps": r"(money|budgeting) app",
    "gaming hardware": r"gaming hardware|mouse|headset", "home goods": r"home goods|homeware",
    "baby products": r"baby", "luggage": r"luggage|suitcase|bag",
}
FLAG_WORDS = {
    "alcohol": r"alcohol|wine|beer|gin|booze",
    "gambling": r"gambl\w*|betting|casino",
    "diet products": r"diet|weight.?loss|slimming",
}
NO = r"\b(no|not|nobody|skip|without|exclude|cannot|can't|never)\b"


class Rejected(ValueError):
    pass


def samples() -> list[dict]:
    return json.loads((HERE / "samples.json").read_text())


def _same(a: str, b: str) -> bool:
    return " ".join(a.split()) == " ".join(b.split())


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if s]


def _amounts(text: str) -> list[int]:
    found = []
    for digits, k in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)(k\b)?", text, re.I):
        found.append(int(float(digits.replace(",", "")) * (1000 if k else 1)))
    return found


def by_rules(text: str) -> Conditions:
    country = next((code for code, pattern in COUNTRY_WORDS.items() if re.search(pattern, text)), None)
    counts = {t: len(re.findall(rf"\b({p})\b", text, re.I)) for t, p in TOPIC_WORDS.items()}
    topic = max(counts, key=counts.get) if any(counts.values()) else None

    max_fee = None
    for sentence in _sentences(text):
        amounts = _amounts(sentence)
        if not amounts:
            continue
        total = re.search(r"\b(total|altogether|in all|for (ten|10) creators)\b", sentence, re.I)
        max_fee = min(1_000_000, amounts[0] // 10 if total else amounts[0])
        break

    adults, share = 0, 40 if country else 0
    for sentence in _sentences(text):
        percent = re.search(r"(\d{1,2})\s?%", sentence)
        if not percent:
            continue
        if re.search(r"adult|18", sentence, re.I):
            adults = min(95, int(percent.group(1)))
        elif country:
            share = min(90, int(percent.group(1)))

    rival, leave_out, keep = None, [], []
    for sentence in _sentences(text):
        negated = re.search(NO, sentence, re.I)
        if negated and re.search(r"paid|deal|promot|sponsor|partner|work(ed)? (with|for)", sentence, re.I):
            rival = next((r for r, p in RIVAL_WORDS.items() if re.search(p, sentence, re.I)), rival)
        if negated:
            leave_out += [f for f, p in FLAG_WORDS.items() if re.search(rf"\b({p})\b", sentence, re.I)]
        ruled = (
            _amounts(sentence) or "%" in sentence or re.search(r"\b(budget is|per creator|audience)\b", sentence, re.I)
            or any(re.search(p, sentence) for p in COUNTRY_WORDS.values())
            or (negated and re.search(r"paid|deal|promot|sponsor|posts about", sentence, re.I))
        )
        if not ruled:
            keep.append(sentence)
    # A meaning search reads "not on a treadmill" as a wish for treadmills, so such clauses are cut.
    looking = re.sub(r",?\s+\b(not|rather than|instead of)\b[^.,!?]*", "", " ".join(keep) or text)
    return Conditions(
        country=country, min_share=share, topic=topic, max_fee=max_fee, rival=rival,
        leave_out=[f for f in LEAVE_OUT if f in leave_out], min_adults=adults,
        looking_for=" ".join(looking.split())[:MAX_LOOKING],
    )


def check(answer: str, brief: str) -> Conditions:
    """A model may only say what the brief supports."""
    found = re.search(r"\{.*\}", answer, re.S)
    if not found:
        raise Rejected("it was not the list of conditions asked for")
    try:
        cond = Conditions.model_validate(json.loads(found.group(0)))
    except (ValueError, ValidationError):
        raise Rejected("it used values the search does not have") from None
    numbers = _amounts(brief)
    if cond.max_fee is not None and cond.max_fee not in numbers + [n // 10 for n in numbers]:
        raise Rejected("its fee limit is not a figure in your brief")
    percents = [int(n) for n in re.findall(r"(\d{1,2})\s?%", brief)]
    if cond.min_adults and cond.min_adults not in percents:
        raise Rejected("its share of adults is not a figure in your brief")
    if cond.min_share not in percents + [0, 40]:
        raise Rejected("its audience share is not a figure in your brief")
    if cond.country and not re.search(COUNTRY_WORDS[cond.country], brief):
        raise Rejected("it named a country your brief does not")
    negated = " ".join(s for s in _sentences(brief) if re.search(NO, s, re.I))
    if cond.rival and not re.search(RIVAL_WORDS[cond.rival], negated, re.I):
        raise Rejected("it left out paid work your brief does not rule out")
    if any(not re.search(rf"\b({FLAG_WORDS[f]})\b", negated, re.I) for f in cond.leave_out):
        raise Rejected("it left out a subject your brief does not rule out")
    return cond


def gateway(brief: str) -> str:
    headers = {"content-type": "application/json", "user-agent": "creator-shortlist-demo"}
    if os.environ.get("LLM_GATEWAY_KEY"):
        headers["authorization"] = "Bearer " + os.environ["LLM_GATEWAY_KEY"]
    body = {
        "messages": [
            {"role": "system", "content": (HERE / "read_brief.txt").read_text()},
            {"role": "user", "content": brief},
        ],
        "max_tokens": 300, "temperature": 0,
    }
    if os.environ.get("LLM_GATEWAY_MODEL"):
        body["model"] = os.environ["LLM_GATEWAY_MODEL"]
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def read(brief: str, ask=None) -> tuple[Conditions, str, str]:
    """Returns the conditions, who read them (recorded, model or rules) and why a model answer was not used."""
    recorded = {r["id"]: r["raw"] for r in json.loads((HERE / "recorded.json").read_text())}
    for sample in samples():
        if _same(brief, sample["brief"]):
            return check(recorded[sample["id"]], brief), "recorded", ""
    if ask is None and os.environ.get("LLM_GATEWAY_URL"):
        ask = gateway
    note = ""
    if ask is not None:
        try:
            return check(ask(brief), brief), "model", ""
        except Rejected as error:
            note = f"A model answered, but {error}, so plain rules read your brief."
        except (OSError, KeyError, IndexError, TypeError, ValueError):
            note = "The model did not answer, so plain rules read your brief."
    return by_rules(brief), "rules", note


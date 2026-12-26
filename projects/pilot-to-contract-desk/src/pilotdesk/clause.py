"""Words the quality clause for the contract. A model may write it; code decides whether anybody sees it."""
import json
import os
import re
import threading
import time

import httpx
from pydantic import BaseModel, Field

MAX_CALLS_PER_HOUR = 60
_lock = threading.Lock()
_calls: list[float] = []
SYSTEM = (
    "You draft one service level clause for a consultancy's statement of work, in plain English, 60 to 160 words, no heading and no list. "
    "Use only the facts given. State that of the cases the system handles without a person, at least RIGHT% are right in a month, and that "
    "at least ALONE% of all cases are handled without a person. Name the kinds of case the system handles and each kind that stays with people. "
    "State that both numbers hold for the mix of cases in the client's volumes and are measured again when that mix changes. "
    "Use no other number. Do not use the words guarantee, ensure, always, never, every or perfect."
)
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_SPELLED = re.compile(rf"\b(?:({'|'.join(TENS)})(?:[ -]({'|'.join(ONES[1:10])}))?|(hundred)|({'|'.join(ONES[2:])}))\b", re.I)
_TOO_MUCH = re.compile(r"\b(guarantee\w*|ensur\w+|always|never|every|perfect\w*|error[- ]free|flawless\w*|100 ?%|without mistakes?)", re.I)


class Facts(BaseModel):
    client: str = Field(min_length=1, max_length=60)
    right: int = Field(ge=0, le=100)
    alone: int = Field(ge=0, le=100)
    by_system: list[str] = Field(min_length=1, max_length=8)
    by_people: list[str] = Field(max_length=8)


def listed(x: list[str]) -> str:
    return x[0] if len(x) == 1 else ", ".join(x[:-1]) + " and " + x[-1]


def plain(f: Facts) -> str:
    people = (f" People at the client keep handling this kind of case in full: {f.by_people[0]}." if len(f.by_people) == 1 else
              f" People at the client keep handling these kinds of case in full: {listed(f.by_people)}." if f.by_people else "")
    return (
        f"The system handles these kinds of case for {f.client}: {listed(f.by_system)}. When its confidence is below the agreed level, it hands "
        f"the case to a person.{people}\n\n"
        f"In a calendar month, at least {f.right}% of the cases the system completes without a person are right. In the same month, the system "
        f"completes at least {f.alone}% of all cases without a person.\n\n"
        "Both numbers rest on the pilot and on the mix of cases in the client's volumes. If the share of each kind changes, both sides measure "
        "again on new cases and agree new numbers."
    )


def _numbers(text: str) -> list[tuple[int, float]]:
    found = [(m.start(), float(m[0])) for m in re.finditer(r"\d+(?:\.\d+)?", text)]
    for m in _SPELLED.finditer(text):
        n = 20 + 10 * TENS.index(m[1].lower()) + (ONES.index(m[2].lower()) if m[2] else 0) if m[1] else 100 if m[3] else ONES.index(m[4].lower())
        found.append((m.start(), float(n)))
    return sorted(found)


def check(text: str, f: Facts) -> list[dict]:
    bare = text
    for name in sorted([f.client, *f.by_system, *f.by_people], key=len, reverse=True):
        bare = re.sub(re.escape(name), " ", bare, flags=re.I)
    low = text.lower()
    sentences = re.split(r"(?<=[.!?;])\s+", bare)

    def stated(number: int, near: str) -> bool:
        return any(number in [n for _, n in _numbers(s)] and re.search(near, s, re.I) for s in sentences)

    allowed = {f.right, f.alone}
    strange = [n for _, n in _numbers(bare) if n not in allowed]
    unnamed = [k for k in f.by_people if k.lower() not in low]
    loud = _TOO_MUCH.search(re.sub(r"100 ?%", "", bare) if 100 in allowed else bare)
    swapped = _order_fault(sentences, f)
    words = len(text.split())

    def line(rule: str, says: str, fault: str) -> dict:
        return {"rule": rule, "says": says, "ok": not fault, "fault": fault}

    return [
        line("right", f"Promises {f.right}% right and no more",
             "" if stated(f.right, r"\bright\b|correct|accura") and swapped != "right" else f"it does not promise {f.right}% right"),
        line("alone", f"Promises {f.alone}% handled without a person",
             "" if stated(f.alone, r"without a person|without human|on its own|alone|automat") and swapped != "alone"
             else f"it does not promise {f.alone}% without a person"),
        line("numbers", "Uses no other number", f"it uses {strange[0]:g}, which the pilot does not back" if strange else ""),
        line("people", "Names each kind that stays with people", f"it leaves out {unnamed[0]}" if unnamed else ""),
        line("mix", "Ties the numbers to the client's mix of cases",
             "" if re.search(r"\bmix\b|share of each kind", low) else "it does not mention the mix"),
        line("words", "Does not claim more than a rate", f"it says \"{loud[0]}\"" if loud else ""),
        line("length", "Is 40 to 220 words long", "" if 40 <= words <= 220 else f"it has {words} words"),
    ]


def _order_fault(sentences: list[str], f: Facts) -> str:
    """Catches the two numbers changing places: a number that stands alone with the other one's words."""
    if f.right == f.alone:
        return ""
    for s in sentences:
        numbers = {n for _, n in _numbers(s)}
        if numbers == {f.alone} and re.search(r"\b(is|are) (right|correct)\b", s, re.I):
            return "right"
        if numbers == {f.right} and re.search(r"of all\b", s, re.I):
            return "alone"
    return ""


def forget() -> None:
    _calls.clear()


def ask_model(f: Facts) -> str:
    with _lock:
        now = time.monotonic()
        _calls[:] = [t for t in _calls if now - t < 3600]
        if len(_calls) >= MAX_CALLS_PER_HOUR:
            raise RuntimeError("busy")
        _calls.append(now)
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(f.model_dump())}], "max_tokens": 500}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"authorization": f"Bearer {key}"} if (key := os.environ.get("LLM_API_KEY")) else {}
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    r = httpx.post(url, json=body, headers=headers, timeout=float(os.environ.get("LLM_TIMEOUT", "20")))
    r.raise_for_status()
    answer = r.json()
    if answer.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    text = answer["choices"][0]["message"]["content"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty")
    return text.strip()


def write(f: Facts, ask=ask_model) -> dict:
    def rules(why: str) -> dict:
        text = plain(f)
        return {"text": text, "by": "rules", "why": why, "checks": check(text, f)}

    if ask is ask_model and not os.environ.get("LLM_GATEWAY_URL"):
        return rules("No language model is connected, so fixed rules wrote this clause.")
    try:
        text = ask(f)
    except (httpx.HTTPError, httpx.InvalidURL, RuntimeError, LookupError, TypeError, ValueError, AttributeError):
        return rules("The language model did not answer, so fixed rules wrote this clause.")
    checks = check(text, f)
    if fault := next((c["fault"] for c in checks if not c["ok"]), ""):
        return rules(f"The language model's clause was not used: {fault}. Fixed rules wrote this one.")
    return {"text": text, "by": "model", "why": "A language model wrote this clause, and it passed the checks below.", "checks": checks}

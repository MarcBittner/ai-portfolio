"""The note a client gets when something about a launch changes. A model may word it; code decides whether it may be shown."""
import json
import os
import re
import threading
import time
from datetime import date
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, Field, model_validator

MAX_CALLS_PER_HOUR = 60
MONTHS = "January February March April May June July August September October November December".split()
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
SPELLED = {w: n for n, w in enumerate(
    "two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
    "nineteen twenty".split(), 2)}
STUDIO = (r"[$€£]|\b(margin|freelanc\w*|understaffed|short[- ]staffed|headcount|day rates?|penalt\w+|other clients?|"
          r"another client|capacity|(short|lack) of (people|engineers|designers|producers|reviewers|staff))\b")
PROMISE = (r"\b(guarante\w+|promise[sd]? (that )?(it|there)|never (fails?|be wrong)|always (right|correct)|flawless\w*|"
           r"error[- ]free|perfect\w*|no mistakes)\b|\b100 ?(%|per ?cent)")
SYSTEM = (
    "You write a short email from an AI studio's head of delivery to a client about one launch. The reader is a "
    "marketing lead, not an engineer. Use only the facts given as JSON. Start with a line 'Subject: ...'. Say the launch "
    "date first, written like 8 February. For each part under 'held': say it does not launch yet, that people should "
    "keep doing that work, and give its test result and the agreed bar in per cent. For each part under 'checked': say "
    "a person approves each output before it goes out, and why. For 'waiting': say the date cannot be named and why. "
    "If anything is held, checked, waiting or moved, end with one clear question the client must answer. Write numbers "
    "as digits, exactly as given; no other numbers. Do not mention staffing, money, other clients, or make guarantees. "
    "Plain words, no headings, no lists, under 150 words.")
_calls: list[float] = []
_lock = threading.Lock()

Name = Annotated[str, Field(min_length=1, max_length=60)]


class Part(BaseModel):
    name: Name
    passed: int = Field(ge=0, le=100)
    bar: float = Field(ge=0, le=100)
    cases: int = Field(ge=0, le=1_000_000)


class Facts(BaseModel):
    client: Name
    work: Name
    decision: Literal["holds", "moves", "none"]
    promised: date
    launch: date | None
    others: list[Name] = Field(default_factory=list, max_length=12)
    ready: list[Name] = Field(default_factory=list, max_length=80)
    held: list[Part] = Field(default_factory=list, max_length=80)
    checked: list[Part] = Field(default_factory=list, max_length=80)
    waiting: list[Part] = Field(default_factory=list, max_length=80)

    @model_validator(mode="after")
    def date_fits(self):
        if (self.decision == "none") != (self.launch is None):
            raise ValueError("A launch needs a date, unless none can be named.")
        return self


def said(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]}"


def listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def score(p: Part) -> str:
    if not p.cases:
        return f"it has not been tested yet, and we agreed on {p.bar:g}%"
    return f"it got {p.passed}% of {p.cases} test cases right, and we agreed on {p.bar:g}%"


def plain(f: Facts) -> str:
    out = []
    if f.decision == "holds":
        subject = f"{f.work}: {said(f.launch)} stands"
        out.append(f"We can keep {said(f.launch)} for the {f.work}, with the change below." if f.held or f.checked else
                   f"The {f.work} is on course to launch on {said(f.launch)}, as agreed.")
    elif f.decision == "moves":
        subject = f"{f.work}: new date, {said(f.launch)}"
        out.append(f"The {f.work} will not be ready on {said(f.promised)}. The date we can stand behind is {said(f.launch)}.")
    else:
        subject = f"{f.work}: {said(f.promised)} is not safe"
        out.append(f"We cannot stand behind {said(f.promised)} for the {f.work}, and I will not give you a new date that I "
                   "do not believe in.")
    if f.ready and f.decision != "none":
        out.append(f"Tested and at the agreed level: {listed(f.ready)}.")
    for p in f.held:
        if p.cases and p.passed >= p.bar:
            out.append(f"We suggest launching without {p.name} for now. In our last test {score(p)}. Your team keeps "
                       "handling it until we add it.")
        else:
            out.append(f"{p.name} is not ready. In our last test {score(p)}. We suggest launching without it. Your team "
                       "keeps handling it, and we add it once it passes.")
    for p in f.checked:
        out.append(f"{p.name} goes live with a person approving each output before it is used. In our last test {score(p)}.")
    for p in f.waiting:
        out.append(f"What holds it up is {p.name}. In our last test {score(p)}.")
    if f.decision == "none":
        out.append("Can we talk this week about what should launch first?")
    elif f.held or f.checked:
        out.append("Are you happy to go ahead this way?" if f.decision == "holds" else
                   "Can you accept the new date, and are you happy to go ahead this way?")
    elif f.decision == "moves":
        out.append("Can you accept the new date?")
    else:
        out.append("Nothing is needed from you today.")
    return f"Subject: {subject}\n\nHello,\n\n" + "\n\n".join(out)


def check(text: str, f: Facts) -> list[dict]:
    """Every rule, passed or not, in the order the page shows them."""
    low = text.lower()
    allowed_dates = {(d.day, d.month) for d in (f.promised, f.launch) if d}
    target = f.launch or f.promised
    bare = text
    for name in [f.client, f.work, *f.ready, *(p.name for p in f.held + f.checked + f.waiting)]:
        bare = re.sub(re.escape(name), " ", bare, flags=re.I)

    month = "|".join(f"{m}|{m[:3]}" for m in MONTHS)
    pattern = rf"(?i)\b(?:(\d{{1,2}})(?:st|nd|rd|th)?(?: of)? ({month})|({month})\.? (\d{{1,2}})(?:st|nd|rd|th)?)\b"
    dates = {(int(a or d), next(i for i, m in enumerate(MONTHS, 1) if m[:3].lower() == (b or c)[:3].lower()))
             for a, b, c, d in re.findall(pattern, bare)}
    numeric = re.findall(r"\b\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}\b", bare)
    weekday = re.findall(rf"(?i)\b({'|'.join(DAYS)}),? (?:the )?(\d{{1,2}})", bare)
    wrong_day = [w for w, n in weekday for d in (f.promised, f.launch)
                 if d and d.day == int(n) and DAYS[d.weekday()].lower() != w.lower()]
    rest = re.sub(pattern, " ", bare)
    parts = f.held + f.checked + f.waiting
    numbers = {f"{p.bar:g}" for p in parts} | {str(x) for p in parts for x in (p.passed, p.cases)}
    numbers |= {str(target.year), str(f.promised.year)}
    used = [n.replace(",", "") for n in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", rest)]
    used += [str(SPELLED[w]) for w in re.findall(r"[a-z]+", rest.lower()) if w in SPELLED]
    strange = [n for n in used if n not in numbers]
    unnamed = [p.name for p in parts if p.name.lower() not in low]
    short = {o: [o, o.split()[0]] if len(o.split()[0]) > 4 else [o] for o in f.others}
    own = {w.lower() for w in f"{f.client} {f.work}".split()}
    others = [o for o, forms in short.items()
              if any(x.lower() not in own and re.search(rf"(?i)\b{re.escape(x)}\b", bare) for x in forms)]
    studio, promise = re.search(STUDIO, bare.lower()), re.search(PROMISE, bare.lower())
    asks = bool(parts) or f.decision != "holds"

    def line(rule: str, says: str, fault: str) -> dict:
        return {"rule": rule, "says": says, "ok": not fault, "fault": fault}

    return [
        line("date", f"Gives {said(target)} and no other date",
             f"it does not give {said(target)}" if (target.day, target.month) not in dates else
             "it gives a date that is not in the plan" if dates - allowed_dates or numeric else
             f"it puts the wrong weekday, {wrong_day[0]}, on a date" if wrong_day else ""),
        line("parts", "Names each part that is held, checked or not ready", f"it leaves out {unnamed[0]}" if unnamed else ""),
        line("numbers", "Uses only numbers from the tests",
             f"it uses the number {strange[0]}, which no test gave" if strange else ""),
        line("clients", "Does not name another client", f"it names another client, {others[0]}" if others else ""),
        line("studio", "Keeps staffing and money inside the studio", f'it says "{studio[0].strip()}"' if studio else ""),
        line("promise", "Does not guarantee what an AI will do", f'it says "{promise[0].strip()}"' if promise else ""),
        line("ask", "Asks the client to decide" if asks else "Asks nothing it does not need",
             "it does not ask the client anything" if asks and "?" not in text else ""),
        line("length", "Is 20 to 220 words long", "" if 20 <= len(text.split()) <= 220 else f"it has {len(text.split())} words"),
    ]


def ask_model(f: Facts) -> str:
    with _lock:
        now = time.monotonic()
        _calls[:] = [t for t in _calls if now - t < 3600]
        if len(_calls) >= MAX_CALLS_PER_HOUR:
            raise RuntimeError("busy")
        _calls.append(now)
    facts = f.model_dump(mode="json", exclude={"others"})
    facts["promised"], facts["launch"] = said(f.promised), said(f.launch) if f.launch else None
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(facts)}],
            "max_tokens": 500}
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
        return rules("No language model is connected, so fixed rules wrote this note.")
    try:
        text = ask(f)
    except (httpx.HTTPError, httpx.InvalidURL, RuntimeError, LookupError, TypeError, ValueError, AttributeError):
        return rules("The language model did not answer, so fixed rules wrote this note.")
    checks = check(text, f)
    fault = next((c["fault"] for c in checks if not c["ok"]), "")
    if fault:
        return rules(f"The language model's note was not used: {fault}. Fixed rules wrote this one.")
    return {"text": text, "by": "model", "why": "A language model wrote this note, and it passed the checks below.",
            "checks": checks}

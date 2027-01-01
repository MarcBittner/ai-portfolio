"""Word the message. A model may write it; code decides whether it may be used."""

import json
import os
import re
import threading
import unicodedata
from datetime import UTC, date, datetime

import httpx

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
NUMBER_WORDS = ["two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million", "half", "double", "twice", "triple", "dozen", "quarter", "third"]
PRIVATE = ("pricing page", "your visit", "you visited", "saw you", "saw that you", "noticed you", "noticed that you",
           "you looked at", "you read", "you downloaded", "your browsing", "tracking", "our records", "ticket", "incident",
           "outage", "invoice", "overdue", "unpaid", "crm", "lead score")
PROMISES = ("free", "discount", "guarantee", "guaranteed", "refund", "unlimited", "best", "fastest", "cheapest", "leading",
            "no risk", "never", "always", "save money", "credit")
CAPITALS = {"i", "tb", "it", "ai", "ok", "hi", "hello", "dear", "monday", "tuesday", "wednesday", "thursday", "friday", *MONTHS}
UNITS = r"(?:gb|mb|pb|kb|eur|usd|euros?|dollars?|days?|weeks?|months?|years?|hours?|minutes?|seconds?|x|times)\b"
LINK = r"https?:|www\.|\b[a-z0-9-]+\.(?:com|io|net|org|ai|dev|co|example)\b"
SYSTEM = """You write one short email for a company that sells cloud backup. Use only the facts given.
Start with "Hi <first name>,". Name the company. Say at most one approved line, word for word. End with one question.
Under 90 words. Write no number, date, price, promise, link or other company that is not in the facts.
Do not say how you know the reader. Answer with the email text only, without a subject or a signature."""
TRIES = 2
used: dict[str, int] = {}
lock = threading.Lock()


class NoModel(Exception):
    pass


def long_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def template(m: dict) -> str:
    f, company = m["facts"], m["company"]
    if m["play"] == "expand":
        body = (f"{company} now stores {f['used_tb']:g} TB of the {f['plan_tb']:g} TB in its plan. That is {f['percent']}%."
                "\n\nI would rather raise this now than on the day the plan is full. Shall we look at the next plan size "
                "together?")
    elif m["play"] == "renew":
        body = (f"The {f['plan_tb']:g} TB backup plan of {company} renews on {long_date(f['renews'])}."
                "\n\nIf your data has grown or moved since you signed, now is a good moment to adjust it. Is there "
                "anything you would like to change before the renewal?")
    else:
        line = f"{m['claims'][0]}\n\n" if m["claims"] else ""
        body = f"I am writing about cloud backup at {company}.\n\n{line}Would a short call about this be useful to you?"
    return f"Hi {m['first']},\n\n{body}"


def has(phrase: str, text: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(phrase.casefold())}(?!\w)", text))


def faults(raw: str, m: dict) -> list[str]:
    """Everything in the text that is not on file or not for the customer. Empty means it may go."""
    out = []
    text = unicodedata.normalize("NFKC", raw)
    if any(unicodedata.category(c) in ("Cf", "Cc", "Co", "Cs") and c not in "\n\r\t" for c in text):
        out.append("It holds hidden characters.")
    lines = "\n".join(" ".join(line.split()) for line in text.splitlines())
    flat = " ".join(text.split())
    words = len(flat.split())
    if not 15 <= words <= 120:
        out.append(f"It has {words} words. A message needs 15 to 120.")
    if not re.match(rf"(hi|hello|dear) {re.escape(m['first'])}\b", flat, re.IGNORECASE):
        out.append(f"It does not greet {m['first']}.")
    if not has(m["company"], flat.casefold()):
        out.append(f"It does not name {m['company']}.")
    if "?" not in flat:
        out.append("It asks the reader no question.")
    for known in [*m["claims"], m["company"], m["first"]]:
        known = " ".join(unicodedata.normalize("NFKC", known).split())
        if known:
            flat = re.sub(rf"(?<!\w){re.escape(known)}(?!\w)", " # ", flat, flags=re.IGNORECASE)
            lines = re.sub(rf"(?<!\w){re.escape(known)}(?!\w)", " # ", lines, flags=re.IGNORECASE)
    low = flat.casefold()
    for name in m["others"]:
        if has(name, low):
            out.append(f"It names {name}, which is not the reader or the reader's company.")
    named = {w for name in m["others"] if has(name, low) for w in name.split()}  # reported above
    # A capital inside a sentence is a name. At the start of a line or sentence nobody can tell.
    for word in dict.fromkeys(re.findall(r"(?<=[\w,;#)] )[^\W\d_a-z][\w-]*", lines)):
        if word[0].isupper() and word.casefold() not in CAPITALS and word not in named:
            out.append(f'The name "{word}" is not on file.')
    for phrase in PRIVATE:
        if has(phrase, low):
            out.append(f'"{phrase}" is for us, not for the customer.')
    for phrase in PROMISES:
        if has(phrase, low):
            out.append(f'"{phrase}" promises something that is not an approved line.')
    if link := re.search(LINK, low):
        out.append(f'It holds a link or address ("{link[0]}").')
    return out + number_faults(flat, m["facts"])


def number_faults(text: str, facts: dict) -> list[str]:
    out = []
    due = date.fromisoformat(facts["renews"]) if facts.get("renews") else None
    month = "|".join(MONTHS)

    def check_date(found):
        g = found.groupdict()
        name, d, y = g["m1"] or g["m2"], int(g["d1"] or g["d2"]), g["y1"] or g["y2"]
        right = due and (due.day, MONTHS[due.month - 1]) == (d, name.lower()) and (not y or int(y) == due.year)
        if not right:
            out.append(f'The date "{found[0].strip()}" is not on file.')
        return " # "

    text = re.sub(rf"\b(?:(?P<d1>\d{{1,2}})(?:st|nd|rd|th)?(?: of)? (?P<m1>{month})(?:,? (?P<y1>\d{{4}}))?"
                  rf"|(?P<m2>{month}) (?P<d2>\d{{1,2}})(?!\d)(?:st|nd|rd|th)?(?:,? (?P<y2>\d{{4}}))?)\b",
                  check_date, text, flags=re.IGNORECASE)
    for name in re.findall(rf"\b({month})\b", text, re.IGNORECASE):
        is_month = name.lower() not in ("may", "march") or name[0].isupper()
        if is_month and not (due and MONTHS[due.month - 1] == name.lower()):
            out.append(f'The month "{name}" is not on file.')
    sizes = {facts[k] for k in ("used_tb", "plan_tb") if k in facts}
    for hit in re.finditer(r"(?P<cur>[$€£]\s?)?(?P<n>\d[\d.,]*)\s*(?P<unit>%|percent\b|tb\b|terabytes?\b|" + UNITS + ")?",
                           text, re.IGNORECASE):
        number, unit = hit["n"].rstrip(".,"), (hit["unit"] or "").lower()
        try:
            value = float(number.replace(",", ""))
        except ValueError:
            value = None
        allowed = {facts.get("percent")} if unit in ("%", "percent") else sizes if unit in ("tb", "", "terabyte",
                                                                                          "terabytes") else set()
        if hit["cur"] or value is None or value not in allowed:
            out.append(f'The number "{hit[0].strip().rstrip(".,")}" is not on file.')
    for word in re.findall(r"[^\W\d_]+", text.casefold()):
        if word in NUMBER_WORDS:
            out.append(f'The number word "{word}" is not on file. Write numbers as digits.')
    return out


def gateway(messages: list[dict]) -> str:
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    url = base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")
    key = os.environ.get("LLM_API_KEY")
    reply = httpx.post(url, timeout=20, headers={"Authorization": f"Bearer {key}"} if key else {},
                       json={"model": os.environ.get("LLM_MODEL", "default"), "messages": messages, "max_tokens": 300})
    reply.raise_for_status()
    got = reply.json()
    if got.get("x_tier") == "offline":
        raise NoModel
    return got["choices"][0]["message"]["content"].strip()


def spend() -> bool:
    today = datetime.now(UTC).date().isoformat()
    with lock:
        if used.get(today, 0) >= int(os.environ.get("LLM_DAY_CAP", "300")):
            return False
        count = used.get(today, 0) + 1
        used.clear()
        used[today] = count
        return True


def write(m: dict, ask=None) -> dict:
    """The model's text when it passes the check, else the template, with what was wrong."""
    fallback = {"by": "template", "text": template(m), "refused": [], "tries": 0}
    if ask is None:
        if not os.environ.get("LLM_GATEWAY_URL"):
            return {**fallback, "note": "No model is connected, so this is the fixed template."}
        ask = gateway
    shown = {"first name": m["first"], "company": m["company"], "purpose": m["play"], **m["facts"],
             "approved lines": m["claims"]}
    talk = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(shown, ensure_ascii=False)}]
    wrong = []
    for n in range(1, TRIES + 1):
        if not spend():
            return {**fallback, "tries": n - 1, "refused": wrong,
                    "note": "The model limit for today is reached, so this is the fixed template."}
        try:
            text = ask(talk)
            wrong = faults(text, m)
        except (httpx.HTTPError, httpx.InvalidURL, NoModel, ValueError, KeyError, IndexError, TypeError, AttributeError):
            return {**fallback, "tries": n, "note": "The model did not answer, so this is the fixed template."}
        if not wrong:
            return {"by": "model", "text": text, "refused": [], "tries": n,
                    "note": "Written by a model. Code found no fault in names, numbers, dates and barred words."}
        talk += [{"role": "assistant", "content": text[:2000]},
                 {"role": "user", "content": "Refused: " + " ".join(wrong) + " Write it again."}]
    return {**fallback, "tries": TRIES, "refused": wrong,
            "note": "The model's text was refused, so this is the fixed template."}

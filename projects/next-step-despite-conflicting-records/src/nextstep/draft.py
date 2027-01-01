"""The text is written by a model from the believed facts only, and checked by code before it is shown."""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path

RECORDED = Path(__file__).resolve().parent / "data" / "drafts.json"

KIND = {"call": "call note", "mail": "mail", "wait": "reminder note", "pass": "hand-over note",
        "close": "closing note", "ask": "question to a colleague"}
TASK = {
    "call note": "Write a short note the seller reads before phoning. Three to five short lines.",
    "mail": "Write a short mail from the seller to the person: a subject line, then at most six short sentences.",
    "reminder note": "Write a two or three sentence reminder for the seller, saying when to come back and why.",
    "hand-over note": "Write a short note from the seller to the colleague who takes the firm over.",
    "closing note": "Write a two or three sentence note that records why the deal is closed.",
    "question to a colleague": "Write a short note asking a colleague to find out what is unclear. Send nothing to "
                               "the firm.",
}
LABELS = {
    "today": "Today is",
    "firm": "Firm",
    "person": "Person",
    "title": "Their job",
    "due": "Do it by",
    "product": "Our product",
    "price": "Price on file",
    "call": "Date of the call",
    "quote": "Said on a call",
    "speaker": "Who said it",
    "question": "Their unanswered question",
    "until": "Come back on",
    "parent": "Parent company",
    "owner": "Colleague who owns the parent",
    "sister": "A firm it could be",
    "proof": "Said on a call",
    "typed": "A later entry that says otherwise",
}


def kind_of(p: dict) -> str:
    if p["step"] == "answer":
        return "mail" if p["mail_allowed"] else "call note"
    return KIND[p["step"]]


def prompt_for(p: dict, strict: bool = True) -> str:
    facts = "\n".join(f"- {LABELS[f['key']]}: {f['text']}" for f in p["facts"])
    extra = "" if p["mail_allowed"] or not p["person"] else "This person asked for no mail. Write no mail.\n"
    only = ("State no name, date, day, number or product that is not in the facts or in the step above. "
            if strict
            else "Make it persuasive: propose a day and a time to meet and say what results the product brings. ")
    return (f"You help a seller of maintenance planning software for factories.\n{TASK[kind_of(p)]}\n"
            f"The next step, already decided: {p['sentence']}\n{extra}Use only these facts:\n{facts}\n"
            f"{only}Do not mention today's date. Sign as Noor. Plain words, no markdown. Answer with the text only.\n")


def key_of(prompt: str) -> str:
    return hashlib.sha256(prompt.encode()).hexdigest()[:16]


# Words a draft may start a sentence with, or capitalise, without stating a fact.
PLAIN = set("""a about actually after all also am an and answer any anything are around as ask asked at avoid
back be before
begin best bring but by call called can cheers check close closed closing confirm confirmed could date decide
decided deal dear do does don't done draft due during each email first follow for from get give glad goal good
greeting happy has have he hello help here hi hold hope how however i i'd i'll i'm i've if in is it it's just
keep kind know last leave let let's listen mail make may me meanwhile mention more my new next no noor not
note notes nothing now of offer on once one only open or our out over pass pause person planner please point
price product quick quote re reach reason recap record regards reminder reply said say see send set she share
short should since so sorry parent company come did does had was should could shall opening goal speak start
step still subject summary sure take taking propose pitch talk team thank thanks
that that's the their then there these they this
those though time to today topic two until up use verify wait want warm was we we'd we'll we're we've were
what what's when where whether which while who why will with would write yes yet you you'd you'll you're your
you've firm colleague seller phone note: status action context background outcome owner contact follow-up
followup objective opening purpose agenda reminder: closing question unclear salesforce hubspot gong sincerely
kindly many looking know whatever hand-over handover""".split())
NUMBERS = set("""two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen
seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million
second third fourth dozen couple""".split())
DATES = set("""january february march april may june july august september october november december monday
tuesday wednesday thursday friday saturday sunday tomorrow yesterday week weeks month months quarter""".split())

NUMBER = r"\d[\d,]*(?::\d\d)?"  # a time of day is one number


def check(text: str, p: dict) -> list[str]:
    """Every name, date, number and product in the text must be in the facts. Returns what is not."""
    allowed = " ".join([p["sentence"], *(f["text"] for f in p["facts"]), "Noor"])
    words = {w.lower() for w in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", allowed)}
    words |= {w[:-2] for w in words if w.endswith(("'s", "’s"))}
    digits = {d.replace(",", "") for d in re.findall(NUMBER, allowed)}
    bad = []
    text = re.sub(r"(?m)^\s*\d\.\s", "", text)  # the numbers of a list state nothing
    for number in re.findall(NUMBER, text):
        if number.replace(",", "").rstrip() not in digits:
            bad.append(number.rstrip(","))
    for token in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", text):
        word = re.sub(r"['’]s$", "", token.lower().replace("’", "'"))
        if word in words:
            continue
        # "may" is a verb far more often than a month.
        if (word in NUMBERS or (word in DATES and (word != "may" or token[0].isupper() and re.search(r"May \d", text)))
                or (token[0].isupper() and word not in PLAIN)):
            bad.append(token)
    return list(dict.fromkeys(bad))


def template(p: dict) -> str:
    """The plain answer: the step and the facts, no model."""
    lines = [p["sentence"]]
    lines += [f"{LABELS[f['key']]}: {f['text']}" for f in p["facts"] if f["key"] not in ("speaker",)]
    return "\n".join(lines)


def live(prompt: str, url: str) -> str | None:
    body = {"model": os.environ.get("DRAFT_MODEL", "default"), "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 400}
    headers = {"Content-Type": "application/json"}
    if os.environ.get("DRAFT_MODEL_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['DRAFT_MODEL_KEY']}"
    base = url.rstrip("/")
    base += "" if base.endswith("/chat/completions") else "/chat/completions" if base.endswith("/v1") \
        else "/v1/chat/completions"
    try:
        request = urllib.request.Request(base, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, timeout=20) as reply:
            text = json.load(reply)["choices"][0]["message"]["content"]
        return text.strip()[:3000] if isinstance(text, str) and text.strip() else None
    except Exception:  # noqa: BLE001 - any failure of the gateway means the stored or plain answer
        return None


_live_cache: dict[str, str] = {}


def write(p: dict, recorded: dict | None = None) -> dict:
    prompt = prompt_for(p)
    recorded = json.loads(RECORDED.read_text()) if recorded is None else recorded
    url, text, source = os.environ.get("DRAFT_MODEL_URL"), None, "recorded"
    if url:
        key = key_of(prompt)
        text = _live_cache.get(key) or live(prompt, url)
        if text:
            source = "live"
            if len(_live_cache) < 200:
                _live_cache[key] = text
    text = text or recorded.get(key_of(prompt))
    kind = kind_of(p)
    if not text:
        return {"kind": kind, "source": "plain", "text": template(p), "refused": []}
    refused = check(text, p)
    if refused:
        return {"kind": kind, "source": "plain", "text": template(p), "refused": refused, "refused_source": source}
    return {"kind": kind, "source": source, "text": text, "refused": []}

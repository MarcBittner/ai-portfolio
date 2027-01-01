"""Turns a manager's message into proposals. Whatever reads it, code checks the answer; nothing is decided here."""

import hashlib
import json
import os
import re
from dataclasses import dataclass
from string import Template

import httpx

from . import data

PROMPT = Template((data.ROOT / "prompt.txt").read_text())
RECORDED = data.ROOT / "recorded" / "answers.json"
QUOTE_STARTS = re.compile(r"^\s*(-{2,}\s*(forwarded|original) message|on .+ wrote:)", re.IGNORECASE)
APPROVAL = re.compile(r"\b(said yes|approved|signed off|is fine|ok'?d|agreed)\b", re.IGNORECASE)
NOT_WANTED = re.compile(r"\b(no need|do not|don't|does not|doesn't|not need|without|no)\b[^,;]*$", re.IGNORECASE)


@dataclass
class Request:
    access: str
    quote: str
    quoted: bool
    claims_approval: bool


@dataclass
class Reading:
    requests: list[Request]
    access_from: str | None
    source: str  # recorded, model, rules or rules-after-failure


def prompt_for(start: str, message: str) -> str:
    access = "\n".join(f"{key}: {item['label']}" for key, item in data.ITEMS.items())
    return PROMPT.substitute(START=start, ACCESS=access, MESSAGE=message)


def own_text_length(message: str) -> int:
    """Where the sender's own words end: at a forwarded header. Lines starting with > are quoted too."""
    position = 0
    for line in message.splitlines(keepends=True):
        if QUOTE_STARTS.match(line):
            break
        position += len(line)
    return position


def is_quoted(message: str, quote: str) -> bool:
    """True when every place the words appear is inside quoted or forwarded text."""
    own = own_text_length(message)
    for found in re.finditer(re.escape(quote), message):
        line_start = message.rfind("\n", 0, found.start()) + 1
        if found.start() < own and not message[line_start:].lstrip().startswith(">"):
            return False
    return True


def sentence_of(message: str, quote: str) -> str:
    return next((s for s in re.findall(r"[^.!?\n]+", message) if quote in s), quote)


def check(answer: dict, message: str, hire: dict, source: str = "model") -> Reading:
    """Keeps only known access that the message really names, and a well-formed date before the start."""
    requests = []
    for row in answer.get("requests") or []:
        access, quote = row.get("access"), row.get("quote")
        if access in data.ITEMS and isinstance(quote, str) and quote and quote in message:
            requests.append(Request(access, quote, is_quoted(message, quote),
                                    bool(row.get("claims_approval")) or bool(APPROVAL.search(sentence_of(message, quote)))))
    wanted = answer.get("access_from")
    if not (isinstance(wanted, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", wanted)
            and wanted < hire["start_date"]):
        wanted = None
    return Reading(requests, wanted, source)


EARLY = {"today": "2027-01-01", "1 january": "2027-01-01", "this week": "2026-12-30",
         "wednesday": "2026-12-30", "thursday": "2026-12-31", "31 december": "2026-12-31",
         "friday": "2027-01-01", "saturday": "2027-01-02", "sunday": "2027-01-03",
         "weekend": "2027-01-02"}


def by_rules(message: str, hire: dict, source: str = "rules") -> Reading:
    """The plain reader: looks for the names of access, skips 'no need for', spots early dates."""
    found, wanted = [], []
    for sentence in re.findall(r"[^.!?\n]+", message):
        lower = sentence.lower()
        for access, item in data.ITEMS.items():
            for alias in [item["label"].lower(), *item["also_called"]]:
                hit = re.search(rf"\b{re.escape(alias)}", lower)
                if hit and not NOT_WANTED.search(lower[: hit.start()]):
                    found.append({"access": access, "quote": sentence[hit.start() : hit.end()]})
                    break
        if re.search(r"\b(access|account|log ?in|get into|switch|enable|let)", lower) and (
                "before the weekend" not in lower):
            wanted += [day for word, day in EARLY.items() if re.search(rf"\b{word}\b", lower)]
    answer = {"requests": found, "access_from": min(wanted, default=None)}
    return check(answer, message, hire, source)


def _ask_gateway(prompt: str) -> dict:
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    response = httpx.post(base + "/v1/chat/completions", timeout=20, json={
        "model": os.environ.get("LLM_MODEL", "default"), "temperature": 0,
        "messages": [{"role": "user", "content": prompt}]})
    response.raise_for_status()
    text = response.json()["choices"][0]["message"]["content"]
    answer = json.loads(text[text.index("{") : text.rindex("}") + 1])
    if not isinstance(answer.get("requests"), list) or not all(isinstance(r, dict) for r in answer["requests"]):
        raise ValueError("not the asked shape")
    return answer


def read(hire: dict, message: str) -> Reading:
    prompt = prompt_for(hire["start_date"], message)
    key = hashlib.sha256(prompt.encode()).hexdigest()[:20]
    recorded = json.loads(RECORDED.read_text())
    if key in recorded:
        return check(recorded[key], message, hire, "recorded")
    if not os.environ.get("LLM_GATEWAY_URL"):
        return by_rules(message, hire)
    try:
        return check(_ask_gateway(prompt), message, hire, "model")
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError):
        return by_rules(message, hire, "rules-after-failure")

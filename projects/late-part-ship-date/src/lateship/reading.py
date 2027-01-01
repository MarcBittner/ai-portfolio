"""Turns a supplier's message into a fixed form, and believes only what stands in the message.

The form is filled by a Claude model: recorded answers by default, a live call when LLM_GATEWAY_URL is set.
The model only reads. Every value must come with words copied from the message, and code checks that the
words are there and say that value.
"""

import hashlib
import json
import os
import re
import urllib.request
from datetime import date
from pathlib import Path

DATA = Path(__file__).parent / "data"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
NAMES = {"part": "part", "drawing": "drawing version", "pieces": "number of pieces", "date": "delivery date",
         "lead_days": "delivery time", "price": "price per set", "valid_until": "date the offer runs out"}
NEEDED = {"new_date": ("part", "drawing", "pieces", "date"),
          "air": ("part", "drawing", "pieces", "date", "price", "valid_until"),
          "quote": ("part", "drawing", "pieces", "lead_days", "price", "valid_until")}


def recorded():
    return json.loads((DATA / "readings.json").read_text())


def _date(words):
    found = re.search(r"\b(\d{1,2}) (" + "|".join(MONTHS) + r")\b", words)
    if not found:
        return None
    return date(2027, MONTHS.index(found[2]) + 1, int(found[1])).isoformat()


def _agrees(field, value, words):
    if field == "part":
        return value in words
    if field in ("date", "valid_until"):
        return _date(words) == value
    pattern = {"drawing": r"(?:drawing|rev) ([A-Z])\b", "pieces": r"(?<![$\d])(\d+)(?!\d)",
               "lead_days": r"(\d+) working days", "price": r"\$(\d+)"}[field]
    return re.findall(pattern, words) == [str(value)]


def check(answer, text):
    """Returns the offers with unproven values blanked, and the questions for the sender."""
    offers, questions = [], list(answer.get("questions", []))
    for raw in answer.get("offers", []):
        if raw.get("kind") not in NEEDED:
            continue
        words = raw.get("words") or {}
        offer = {"kind": raw["kind"], "words": {}}
        for field, name in NAMES.items():
            value, quoted = raw.get(field), words.get(field)
            proven = (value is not None and isinstance(quoted, str) and quoted != "" and quoted in text
                      and _agrees(field, value, quoted))
            offer[field] = value if proven else None
            if proven:
                offer["words"][field] = quoted
            elif field in NEEDED[raw["kind"]]:
                questions.append(f"Please state the {name}: we could not read it in your message.")
        offers.append(offer)
    return offers, questions


def _complete(name, offers):
    wanted = ["air", "new_date"] if name.startswith("mail") else ["quote"]
    return (sorted(o["kind"] for o in offers) == wanted
            and all(o[f] is not None for o in offers for f in NEEDED[o["kind"]])
            and all(1 <= o["pieces"] <= 5 for o in offers))


def ask_gateway(url, prompt):
    if not url.endswith("/chat/completions"):
        url = url.rstrip("/") + "/chat/completions"
    body = {"model": os.environ.get("LLM_MODEL", "default"), "messages": [{"role": "user", "content": prompt}]}
    headers = {"Content-Type": "application/json"}
    if os.environ.get("LLM_GATEWAY_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_GATEWAY_KEY']}"
    request = urllib.request.Request(url, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def read(name, text, live=True):
    url = os.environ.get("LLM_GATEWAY_URL") if live else None
    if url:
        try:
            answer = json.loads(ask_gateway(url, (DATA / "prompt.txt").read_text() + text))
            offers, questions = check(answer, text)
            if _complete(name, offers):
                return {"source": "live", "offers": offers, "questions": questions}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
            pass
    saved = recorded()[name]
    if saved["sha256"] != hashlib.sha256(text.encode()).hexdigest():
        raise ValueError(f"the recorded answer for {name} belongs to another text")
    offers, questions = check(saved["answer"], text)
    return {"source": "recorded", "offers": offers, "questions": questions}

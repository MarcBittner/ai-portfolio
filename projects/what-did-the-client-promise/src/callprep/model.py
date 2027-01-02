"""The two fixed prompts, and the recorded answers of a Claude model to them."""

import hashlib
import json
import re
from datetime import date
from functools import cache
from pathlib import Path

RECORDED = Path(__file__).parent / "data" / "recorded.jsonl"

FIRST = """You read coaching calls between a coach and a real estate agent, the client. The client is {client}.
List every next step for {first} that came out of the calls: what {first} said {first} would do, every step the coach set \
for {first} whether or not {first} clearly agreed (checks after you decide that), and later news about an earlier one \
(moved to a new date, done, or dropped).

Answer with JSON only, no other text:
{{"items":[{{"call":1,"turn":4,"quote":"...","what":"...","claim":"...","kind":"calls","subject":"...",\
"count":null,"due_date":null,"change":"new","of":null}}]}}

- call, turn: the numbers shown below. The turn in which the step was put into words.
- quote: words copied letter for letter from that one turn.
- what: a short label starting with a verb.
- claim: one sentence, for example "{first} will ..." or, for a dropped one, "{first} dropped ...".
- kind: calls, listing, contacts (entering contacts), video, ad or other.
- subject: who or what it is about, two or three words.
- count: a number if the turn says how many, else null.
- due_date: YYYY-MM-DD if a date was said, else null.
- change: new, moved, kept or dropped. of: for a change, the position (from 0) of the earlier item in your list.

{calls}
"""

SECOND = """A record says something about what a client committed to in a coaching call. \
Read only the turns below and judge the claim.

Claim: {claim}

{turns}

Answer with JSON only: {{"verdict":"supported","why":"one short sentence"}}
verdict is supported (the client's own words say this, or clearly accept it), not_supported (they do not) \
or cannot_tell (the words leave it open).
"""


class MissingRecording(Exception):
    pass


def transcript(number, day, turns):
    lines = [f"Call {number}, {date.fromisoformat(day):%A %B %-d, %Y}"]
    for t in turns:
        who = "Coach" if t["role"] == "coach" else "Client"
        lines.append(f"{t['turn_no']}. {who} {t['speaker']}: {t['text']}")
    return "\n".join(lines)


def first_prompt(client, first, calls):
    shown = "\n\n".join(transcript(n, c["date"], c["turns"]) for n, c in enumerate(calls, 1))
    return FIRST.format(client=client, first=first, calls=shown)


def second_prompt(claim, number, call, turn_no):
    window = [t for t in call["turns"] if abs(t["turn_no"] - turn_no) <= 2]
    return SECOND.format(claim=claim, turns=transcript(number, call["date"], window))


def key(prompt):
    return hashlib.sha256(prompt.encode()).hexdigest()


@cache
def recordings():
    if not RECORDED.exists():
        return {}
    return {r["key"]: r for r in map(json.loads, RECORDED.read_text().splitlines())}


def parse_answer(text):
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("the answer holds no JSON object")
    return json.loads(match.group())


def recorded(prompt):
    found = recordings().get(key(prompt))
    if not found:
        raise MissingRecording("no recorded answer for this prompt: run python -m callprep.record")
    return parse_answer(found["answer"])

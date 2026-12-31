"""Read each note into one reason. A model does it; code checks the answer."""

import json
import os
import re
from pathlib import Path

import httpx

RECORDED = Path(__file__).parent / "recorded"

# The six elements of a standard written order, plus "no order yet". These a doctor's office can fix.
DOCTOR_REASONS = {
    "signature": "the doctor's signature is missing",
    "order_date": "the order date is missing",
    "quantity": "the quantity is missing",
    "description": "the description of the item is missing",
    "practitioner": "the doctor's name or NPI is missing",
    "beneficiary": "the patient's name or Medicare ID is missing",
    "no_order": "no written order has arrived",
}
OTHER_REASONS = {
    "not_reached": "we cannot reach the person",
    "cost": "the price or the person's share is too high",
    "elsewhere": "the person went to another supplier",
    "insurer_wait": "the insurer has not decided yet",
    "has_supplies": "the person still has supplies at home",
    "delivery": "the address or the stock is the problem",
    "unclear": "not clear from the note",
}
REASONS = DOCTOR_REASONS | OTHER_REASONS


def prompt_for(notes: list) -> str:
    codes = "\n".join(f"- {code}: {text}" for code, text in REASONS.items())
    numbered = "\n".join(f"{i}. {note}" for i, note in enumerate(notes, 1))
    return f"""Workers at a company that ships medical supplies to people at home leave a short note on each order that
stands still. Read each note and give the one reason the order stands still.

Reasons:
{codes}

Use "unclear" when the note does not say the reason, or names two or more different problems.
Answer with one JSON object only, from note number to reason code, for example {{"1": "cost", "2": "unclear"}}.
No other text.

Notes:
{numbered}
"""


def batches(notes: list, size: int = 50):
    for i in range(0, len(notes), size):
        yield notes[i : i + size]


def parse(answer: str, notes: list) -> dict:
    """Keep only answers that name a note we sent and a reason on the list."""
    found = re.search(r"\{.*\}", answer, re.DOTALL)
    if not found:
        return {}
    try:
        data = json.loads(found.group())
    except ValueError:
        return {}
    out = {}
    for i, note in enumerate(notes, 1):
        code = data.get(str(i))
        if isinstance(code, str):
            out[note] = code if code in REASONS else "unclear"
    return out


KEYWORDS = (
    ("signature", r"\bsig|signed|signature|stamp"),
    ("order_date", r"\bdate|\bdt\b|undated"),
    ("quantity", r"\bqty|quantity|how many|count|amount"),
    ("description", r"descri|item (line|field)|what item|what was ordered"),
    ("practitioner", r"\bnpi|prescriber name|provider name"),
    ("beneficiary", r"\bmbi|medicare id|member id|patient name"),
    ("no_order", r"no written order|nothing from|not in fax|hasn't sent|never arrived"),
    ("not_reached", r"no answer|voicemail|\bvm\b|reach|pick up|call back"),
    ("cost", r"copay|afford|expensive|cost|price|deductible|pocket"),
    ("elsewhere", r"another|competitor|switched"),
    ("insurer_wait", r"auth|insur|plan|payer"),
    ("has_supplies", r"at home|left over|extra|stocked|running low|box"),
    ("delivery", r"address|stock|courier|warehouse|ship-to"),
)


def keyword_read(note: str) -> str:
    """The rule without a model: the only listed word group that matches, else unclear."""
    hits = [code for code, pattern in KEYWORDS if re.search(pattern, note, re.IGNORECASE)]
    return hits[0] if len(hits) == 1 else "unclear"


def recorded() -> dict:
    path = RECORDED / "readings.json"
    return json.loads(path.read_text()) if path.exists() else {}


def labels() -> list:
    """The notes labelled by hand before any model read them."""
    return [json.loads(line) for line in (RECORDED / "labels.jsonl").read_text().splitlines()]


def gateway_set() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def live(notes: list, post=httpx.post) -> dict:
    """Ask the gateway about every note. Raises when it fails or leaves notes out."""
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    url = base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")
    headers = {}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    out = {}
    for batch in batches(notes):
        reply = post(
            url,
            headers=headers,
            timeout=60,
            json={"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0,
                  "messages": [{"role": "user", "content": prompt_for(batch)}]},
        )
        reply.raise_for_status()
        got = parse(reply.json()["choices"][0]["message"]["content"], batch)
        if len(got) != len(batch):
            raise ValueError("the model left notes unanswered")
        out.update(got)
    return out


def readings(notes: list, post=httpx.post) -> tuple:
    """(reason per note, who read them): live model, else recorded answers, else the word rule."""
    if gateway_set():
        try:
            return live(notes, post), "live"
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            pass
    saved = recorded()
    if all(n in saved for n in notes):
        return {n: saved[n] if saved[n] in REASONS else "unclear" for n in notes}, "recorded"
    return {n: keyword_read(n) for n in notes}, "rules"

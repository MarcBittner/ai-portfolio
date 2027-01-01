"""Facts read from free notes: recorded answers of a Claude model, or a live model if one is set.

Either way code checks each fact. A fact whose quoted words are not in the note is turned into "unsure",
which sends the patient to a nurse instead of dropping the mention.
"""
import hashlib
import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).parent / "data"
PROMPT = (DATA / "note_prompt.txt").read_text()
SAYS = {"glp1": {"takes", "stopped", "never", "unsure"}, "heart_attack": {"had", "none", "unsure"},
        "diabetes": {"type2", "type1", "prediabetes", "unsure"}, "lab": {"hba1c", "ldl", "egfr", "bmi"}}


def key(date: str, text: str) -> str:
    return hashlib.sha256(f"{date}\n{text}".encode()).hexdigest()[:16]


def check(fact, text: str) -> dict | None:
    if not isinstance(fact, dict) or fact.get("topic") not in SAYS:
        return None
    topic, quote, when, value = fact["topic"], fact.get("quote"), fact.get("when"), fact.get("value")
    sound = (fact.get("says") in SAYS[topic] and isinstance(quote, str) and quote and quote in text
             and (when is None or isinstance(when, str) and when in text)
             and (value is None or isinstance(value, int | float) and f"{value:g}" in quote))
    if sound:
        return fact
    if topic == "lab":
        return None
    return {"topic": topic, "says": "unsure", "quote": text, "when": None}


def gateway(prompt: str) -> list:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "user", "content": prompt}], "max_tokens": 600}).encode(),
        headers={"content-type": "application/json", "user-agent": "study-entry-rule-line-finder"})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = json.load(r)
    if body.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    text = body["choices"][0]["message"]["content"].strip()
    facts = json.loads(text.removeprefix("```json").removeprefix("```").removesuffix("```"))
    if not isinstance(facts, list):
        raise TypeError("not a list")
    return facts


def read_notes(records: list[dict], ask=gateway) -> tuple[dict, str]:
    """Returns the checked facts per note and where they came from."""
    notes = {key(x["date"], x["text"]): x for r in records for x in r["lines"] if x["kind"] == "Note"}
    answers = json.loads((DATA / "note_readings.json").read_text())
    source = "recorded"
    if ask and os.environ.get("LLM_GATEWAY_URL"):
        def one(item):
            name, note = item
            return name, ask(PROMPT.replace("{date}", note["date"]).replace("{text}", note["text"]))
        try:
            with ThreadPoolExecutor(6) as pool:
                answers, source = dict(pool.map(one, notes.items())), "live"
        except (OSError, RuntimeError, KeyError, ValueError, TypeError, AttributeError):
            source = "recorded_after_failure"
    checked = {name: [f for f in (check(raw, notes[name]["text"]) for raw in answers.get(name, [])) if f]
               for name in notes}
    return checked, source

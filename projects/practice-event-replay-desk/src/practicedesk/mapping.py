"""The model proposes how to read the new payload shape. Code decides whether it is right."""

from __future__ import annotations

import json
import re

from . import day, llm, pipeline

MULTIPLIERS = (1, 100)
SYSTEM = ("Find the field that holds the payment amount (not the fee) in a webhook. Reply with JSON only: "
          '{"path":"<dot path>","multiply":1} with multiply 1 if that field is already in cents, or 100 if it is in dollars. '
          "Minor units are cents, so never multiply them. "
          'Example: {"total":{"cents":900},"tax":{"cents":10}} gives {"path":"total.cents","multiply":1}')


def samples() -> list[day.Event]:
    return [e for e, _ in pipeline.hardened(day.events()).dead]


def check(mapping: dict) -> dict:
    """Dry run against the booked copays, which the model never sees."""
    path, mult = mapping.get("path"), mapping.get("multiply")
    if not isinstance(path, str) or not re.fullmatch(r"[a-z_]+(\.[a-z_]+)*", path) or mult not in MULTIPLIERS:
        return {"accepted": False, "reason": "not a field path with multiply 1 or 100", "rows": []}
    appts, rows = day.appointments(), []
    for e in samples():
        got = pipeline.read_amount(e.payload, {"path": path, "multiply": mult})
        want = appts[e.appt]["copay_cents"]
        rows.append({"appt": e.appt, "read_cents": got, "booked_cents": want, "match": got == want})
    bad = [r for r in rows if not r["match"]]
    reason = (f"matches the booked copay on all {len(rows)} dead letters" if not bad else
              f"{len(bad)} of {len(rows)} amounts disagree with the booked copay")
    return {"accepted": not bad, "reason": reason, "rows": rows}


def rules_guess(payload: dict) -> dict:
    amount = payload.get("amount", {})
    if "minor_units" in amount:
        return {"path": "amount.minor_units", "multiply": 1}
    return {"path": "amount.decimal", "multiply": 100}


def parse(text: str) -> dict | None:
    found = re.search(r"\{[^{}]*\}", text)
    if not found:
        return None
    try:
        data = json.loads(found.group(0))
    except ValueError:
        return None
    return {"path": data.get("path"), "multiply": data.get("multiply")}


def propose(visitor: str = "") -> dict:
    payload = samples()[0].payload
    model: dict = {"used": False}
    try:
        ans = llm.chat(SYSTEM, "Old events had amount_cents (integer cents). New event:\n" + json.dumps(payload), visitor, max_tokens=40)
        guess = parse(ans.text)
        model = {"used": True, "tier": ans.tier, "label": ans.label, "raw": ans.text[:300]}
        if guess:
            verdict = check(guess)
            if verdict["accepted"]:
                return {"source": "model", "mapping": guess, "check": verdict, "model": model, "payload": payload}
            model["rejected"] = verdict["reason"]
        else:
            model["rejected"] = "reply was not the JSON asked for"
    except llm.LLMUnavailable as exc:
        model["note"] = f"model not available ({exc})"
    guess = rules_guess(payload)
    return {"source": "fixed rules", "mapping": guess, "check": check(guess), "model": model, "payload": payload}

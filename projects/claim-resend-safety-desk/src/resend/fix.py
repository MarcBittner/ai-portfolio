"""Suggests one change for a rejected claim. The value has to stand in another record of the clinic, and a person applies it."""

import json
import os
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import date

import httpx

from .decide import scrub
from .sample import EVIDENCE, SOURCES

SYSTEM = ("You help a medical biller with a rejected claim. Read the rejection and the clinic's other records. Pick the one claim field that has to change and take the new value "
          'from those records, exactly as written. Answer with one JSON object: {"field": "...", "value": "...", "reason": "one short sentence"}. If the records do not settle it, use an empty field.')
BY_CODE = {"164": "member_id", "255": "dx", "158": "member_dob"}
NAMES = {"member_id": "member ID", "member_dob": "subscriber's date of birth", "dx": "diagnosis code", "cpt": "procedure code", "relation": "relation to the subscriber"}
CALLS, WINDOW = 40, 600
_recent: deque[float] = deque()
_lock = threading.Lock()
_slots = threading.Semaphore(3)


class NoModel(RuntimeError):
    pass


def gateway(system: str, prompt: str) -> tuple[str, str]:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        raise NoModel("no model is connected")
    with _lock:
        now = time.monotonic()
        while _recent and now - _recent[0] > WINDOW:
            _recent.popleft()
        if len(_recent) >= CALLS:
            raise NoModel("the model has had its share of calls for now")
        _recent.append(now)
    if not _slots.acquire(timeout=5):
        raise NoModel("the model is busy")
    try:
        key = os.environ.get("LLM_GATEWAY_KEY", "")
        body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 200, "temperature": 0}
        if os.environ.get("LLM_MODEL"):
            body["model"] = os.environ["LLM_MODEL"]
        r = httpx.post(url + ("/chat/completions" if url.endswith("/v1") else "/v1/chat/completions"), json=body, headers={"Authorization": f"Bearer {key}"} if key else {},
                       timeout=httpx.Timeout(25, connect=4))
        r.raise_for_status()
        data = r.json()
        if data.get("x_tier") == "offline":
            raise NoModel("no model is connected")
        return str(data["choices"][0]["message"]["content"]), str(data.get("x_label") or data.get("model") or "language model")[:60]
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, AttributeError) as e:
        raise NoModel("the model did not answer") from e
    finally:
        _slots.release()


def problem(claim: dict[str, str], evidence: dict[str, str], field: str, value: str, today: date) -> str:
    """Why a suggestion may not be shown, or nothing."""
    if field not in evidence:
        return "it names a field that no other record covers"
    if value != evidence[field]:
        return "its value is not the one in the clinic's records"
    if value == claim[field]:
        return "the claim already has this value"
    changed = {**claim, field: value} | ({"dob": value} if field == "member_dob" and claim["relation"] == "self" and claim["dob"] == claim["member_dob"] else {})
    new = set(scrub(changed, today)) - set(scrub(claim, today))
    return f"it would bring in a new fault: {next(iter(new))}" if new else ""


def _rule(claim: dict[str, str], decision: dict, evidence: dict[str, str]) -> tuple[str, str]:
    if "belongs to another person" in decision["why"] and evidence.get("relation") != claim["relation"]:
        return "relation", "The registration form lists the patient as a dependent of this subscriber."
    code = re.search(r"\bA\d:(\d+)", decision["why"])
    field = BY_CODE.get(code[1], "") if code else ""
    return field, f"Status code {code[1]} points at the {NAMES[field]}." if field and code else ""


def suggest(claim: dict[str, str], decision: dict, today: date, chat: Callable[[str, str], tuple[str, str]] = gateway) -> dict:
    evidence = EVIDENCE.get(claim["id"], {})
    if decision["action"] != "fix":
        return {"field": "", "value": "", "reason": "This claim has nothing to fix.", "by": "rules", "note": "", "source": ""}
    note = ""
    try:
        shown = "\n".join(f"{SOURCES[k]}: {k} = {v}" for k, v in evidence.items())
        raw, name = chat(SYSTEM, f"Rejection: {decision['why']}\n\nClaim:\n" + "\n".join(f"{k} = {claim[k]}" for k in evidence) + f"\n\nOther records:\n{shown}")
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        got = json.loads(m[0]) if m else {}
        field, value = str(got.get("field", "")), str(got.get("value", ""))
        bad = problem(claim, evidence, field, value, today) if field else "it found nothing to change"
        if not bad:
            return {"field": field, "value": value, "reason": str(got.get("reason", ""))[:200], "by": "model", "note": f"Suggested by {name}. The value was found in the {SOURCES[field]}.", "source": SOURCES[field]}
        note = f"The model's answer was not used: {bad}."
    except NoModel as e:
        note = f"Suggested by a fixed rule, because {e}."
    except (ValueError, AttributeError):
        note = "The model's answer could not be read, so a fixed rule was used."
    field, reason = _rule(claim, decision, evidence)
    if field and not problem(claim, evidence, field, evidence[field], today):
        return {"field": field, "value": evidence[field], "reason": reason, "by": "rules", "note": note, "source": SOURCES[field]}
    differ = " and ".join(NAMES[k] for k, v in evidence.items() if v != claim[k])
    hint = f"The clinic's records differ from the claim in: {differ}. Compare it with the payer's message and change it by hand." if differ else "The clinic's records agree with the claim, so read the payer's message."
    return {"field": "", "value": "", "reason": f"No fixed rule covers this rejection. {hint}", "by": "rules", "note": note.replace("Suggested by a fixed rule, because", "No model was used:"), "source": ""}

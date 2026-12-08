"""Model calls through the shared LLM gateway. The model reads, diagnoses and drafts; the servers decide."""

from __future__ import annotations

import json
import os
import re
import urllib.request

from .faults import FAULTS, UNKNOWN, read_keywords

TIMEOUT = 25
PICK_TIMEOUT = 12  # the visitor is waiting on this one before anything runs
CAUSES = [k for k in FAULTS]

PICK_SYSTEM = ("An engineer describes a worry about a database cutover. Pick the one failure it describes.\n"
               + "\n".join(f"{k}: {v}" for k, v in FAULTS.items())
               + f"\n{UNKNOWN}: the worry is about something else.\nAnswer with the name only.")
DIAGNOSE_SYSTEM = ("You read the log of a database cutover rehearsal. Name the cause of the failure.\n"
                   + "\n".join(f"{k}: {v}" for k, v in FAULTS.items() if k != "none")
                   + "\nnone: every step passed.\nAnswer with the name only.")
NOTICE_SYSTEM = ("Write two short, warm sentences to a nonprofit client about the result of a database move rehearsal. "
                 "Use only the facts given. Do not add numbers or promises.")


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def call(system: str, user: str, max_tokens: int, visitor: str = "", timeout: int = TIMEOUT) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                              "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def _ask(system: str, user: str, max_tokens: int, visitor: str, timeout: int = TIMEOUT) -> tuple[str, str, str]:
    """(reply, tier, label); reply is '' when no model answered."""
    if not enabled():
        return "", "offline", "no gateway configured"
    try:
        text, tier, label = call(system, user, max_tokens, visitor, timeout)
    except Exception as exc:  # any gateway failure falls back to code
        busy = getattr(exc, "code", None) == 429
        return "", "offline", "shared model is busy, try again" if busy else f"gateway unreachable ({type(exc).__name__})"
    return ("" if tier == "offline" else text), tier, label


def _choice(reply: str, allowed: list[str]) -> str | None:
    found = [a for a in allowed if re.search(rf"\b{a}\b", reply.lower())]
    return found[0] if len(found) == 1 else None


def pick_fault(worry: str, visitor: str = "") -> dict:
    keywords = read_keywords(worry)
    reply, tier, label = _ask(PICK_SYSTEM, worry, 12, visitor, PICK_TIMEOUT)
    chosen = _choice(reply, [*FAULTS, UNKNOWN])
    if chosen is None:
        note = "the model gave no usable answer, keyword reader used" if reply else "keyword reader used"
        return {"fault": keywords, "by": "keywords", "tier": tier, "label": label, "note": note, "keywords": keywords}
    return {"fault": chosen, "by": "model", "tier": tier, "label": label, "note": "", "keywords": keywords}


def _mask(evidence: str) -> str:
    # Non-zero numbers vary run to run; masking them lets the gateway cache one answer per outcome.
    evidence = re.sub(r"\d+ signatures behind", "N signatures behind", evidence)
    return re.sub(r"[1-9][0-9-]*", "N", evidence)[:160]


def log_text(result: dict) -> str:
    return "\n".join(f"{x['id']} {'PASS' if x['ok'] else 'FAIL'}: {_mask(x['evidence'])}"
                     for x in result["steps"] if x["id"] not in ("abort", "preflight"))


def diagnose(result: dict, visitor: str = "") -> dict:
    reply, tier, label = _ask(DIAGNOSE_SYSTEM, log_text(result), 12, visitor)
    answer = _choice(reply, CAUSES)
    return {"model_cause": answer, "measured_cause": result["cause"], "agrees": answer == result["cause"] if answer else None,
            "tier": tier, "label": label}


def facts(result: dict) -> str:
    outcome = ("the switch to the new database and the way back both worked and nothing was lost"
               if result["verdict"] == "GO" else
               f"the rehearsal stopped because of this problem: {FAULTS[result['cause']]} "
               "The live move will wait until it is fixed")
    seconds = result["longest_write_pause_ms"] // 1000 + 1
    return (f"This was a rehearsal, not the live move: {outcome}. "
            f"The longest pause in test sign-ups was under {seconds} second{'s' if seconds > 1 else ''}.")


def grounded(reply: str, source: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 700 and set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", source))


def notice(result: dict, visitor: str = "") -> dict:
    source = facts(result)
    reply, tier, label = _ask(NOTICE_SYSTEM, source, 110, visitor)
    if reply and not reply.rstrip().endswith((".", "!", "?")):
        reply = reply[: max(reply.rfind(m) for m in ".!?") + 1]
    if reply and grounded(reply, source):
        return {"text": reply, "tier": tier, "label": label, "checked": "every number appears in the measured facts"}
    why = "model reply rejected (a number not in the facts)" if reply else "no model answer"
    return {"text": source, "tier": tier, "label": label, "checked": f"{why}; showing the measured facts"}

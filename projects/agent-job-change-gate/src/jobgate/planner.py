"""Turns a plain request into operations. The model drafts; the parser and the policy decide."""

import re

from . import llm, operations

SYSTEM = (
    "Turn the request into scheduler operations. Reply with one line per operation and nothing "
    "else, as: op | job_id | value\n"
    "op is one of reschedule (value HH:MM), set_retries (value 0-5), set_enabled (value true or "
    "false), add_dependency (value job_id), remove_dependency (value job_id).\n"
    "Example request: Move log archive to 03:15\nExample reply: reschedule | log_archive | 03:15"
)

ALIASES = {
    "fx_rates_load": ["fx rates", "fx load", "exchange rates"],
    "ledger_extract": ["ledger extract", "erp extract"],
    "warehouse_snapshot": ["warehouse snapshot", "snapshot"],
    "log_archive": ["log archive"],
    "revenue_recognition": ["revenue recognition", "rev rec"],
    "vendor_payments": ["vendor payment", "payment run"],
    "gl_consolidation": ["gl consolidation", "consolidation"],
    "exec_dashboard": ["executive dashboard", "dashboard"],
}
WORDS = {"once": 1, "twice": 2, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


def _mentions(text: str) -> list[str]:
    hits = []
    for job, names in ALIASES.items():
        at = [text.find(n) for n in [*names, job] if n in text]
        if at:
            hits.append((min(at), job))
    return [job for _, job in sorted(hits)]


def rules(request: str, jobs: dict) -> list[dict]:
    ops = []
    for part in re.split(r"\s+and then\s+|;\s*|\.\s+|\s+and also\s+", request.lower()):
        found = _mentions(part)
        if not found:
            continue
        job = found[0]
        time = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", part)
        count = re.search(r"\b([0-5]|once|twice|one|two|three|four|five)\b", part)
        if "retr" in part and count:
            n = WORDS.get(count[1]) if count[1] in WORDS else int(count[1])
            ops.append({"op": "set_retries", "job": job, "value": n})
        elif len(found) > 1 and re.search(r"stop|no longer|don't wait|drop", part):
            ops.append({"op": "remove_dependency", "job": job, "value": found[1]})
        elif len(found) > 1 and re.search(r"wait|after|depend", part):
            ops.append({"op": "add_dependency", "job": job, "value": found[1]})
        elif re.search(r"turn off|disable|pause|switch off", part):
            ops.append({"op": "set_enabled", "job": job, "value": False})
        elif re.search(r"turn on|enable|resume", part):
            ops.append({"op": "set_enabled", "job": job, "value": True})
        elif time:
            value = f"{int(time[1]):02d}:{time[2]}"
            ops.append({"op": "reschedule", "job": job, "value": value})
    return [operations.validate(o, jobs) for o in ops]


def parse_reply(text: str, jobs: dict) -> list[dict]:
    ops = []
    for line in text.strip().splitlines():
        parts = [p.strip().strip("`") for p in line.split("|")]
        if len(parts) != 3:
            continue
        name, job, value = parts
        if name == "set_retries" and value.isdigit():
            value = int(value)
        elif name == "set_enabled" and value.lower() in ("true", "false"):
            value = value.lower() == "true"
        ops.append(operations.validate({"op": name, "job": job, "value": value}, jobs))
    if not ops:
        raise operations.Invalid("the reply held no operation")
    return ops


def plan(request: str, jobs: dict, use_model: bool, visitor: str = "") -> dict:
    expected = rules(request, jobs)
    note = ""
    if use_model:
        ids = ", ".join(jobs)
        try:
            reply = llm.chat(SYSTEM, f"Job ids: {ids}\nRequest: {request}", 60, visitor)
            drafted = parse_reply(reply.text, jobs)
            # A draft that disagrees with the literal request is never sent to the policy.
            if expected and drafted != expected:
                raise operations.Invalid("the draft did not match what the request says")
            named = set(_mentions(request.lower()))
            if any(o["job"] not in named for o in drafted):
                raise operations.Invalid("the draft touched a job the request does not name")
            return {"ops": drafted, "source": f"model ({reply.source})", "note": ""}
        except llm.Unavailable as e:
            note = f"Model unavailable: {e}."
        except operations.Invalid as e:
            note = f"Model draft rejected: {e}."
    return {"ops": expected, "source": "rule parser", "note": note}

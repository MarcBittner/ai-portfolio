"""Post-session review for the engineering manager. Facts are counted from the record; a model
may write the paragraph, and it is rejected if it states a number the facts do not contain."""
from __future__ import annotations

import re

from . import llm


def facts(r: dict, record: list[dict]) -> dict:
    mine = [e for e in record if e["request"] == r["id"]]
    return {
        "who": r["who"], "device": r["fields"]["device"], "mode": r["fields"]["mode"],
        "state": r["state"], "approved_by": r["approved_by"],
        "commands_run": sum(e["kind"] == "command" for e in mine),
        "commands_blocked": sum(e["kind"] == "blocked" for e in mine),
        "blocked": [e["detail"] for e in mine if e["kind"] == "blocked"],
    }


def template(f: dict) -> str:
    text = (f"{f['who']} asked for {f['mode']} access to {f['device']}. The session is {f['state']}"
            + (f", approved by {f['approved_by']}" if f["approved_by"] else "") + ". "
            f"Commands run: {f['commands_run']}. Commands blocked: {f['commands_blocked']}.")
    if f["blocked"]:
        text += " Follow up on: " + "; ".join(f["blocked"]) + "."
    else:
        text += " No follow-up needed."
    return text


def grounded(text: str, f: dict) -> bool:
    allowed = set(re.findall(r"\d+(?:\.\d+)?", str(f)))
    return set(re.findall(r"\d+(?:\.\d+)?", text)) <= allowed


def contradicts(text: str, f: dict) -> bool:
    claims_run = re.search(r"commands? (?:were|was) (?:run|executed)|ran successfully", text, re.I)
    return bool(claims_run) and not f["commands_run"]


def write(r: dict, record: list[dict], use_model: bool, visitor: str = "") -> dict:
    f = facts(r, record)
    plain = template(f)
    if not use_model:
        return {"text": plain, "by": "deterministic template", "facts": f}
    got = llm.chat(
        "You write a three sentence session review for an engineering manager. Use only the facts "
        "given. Say what happened and what to follow up. No new numbers.",
        plain, plain, visitor=visitor, max_tokens=130,
    )
    if got["tier"] == "offline":
        return {"text": plain, "by": got["label"], "facts": f}
    if not grounded(got["text"], f):
        return {"text": plain, "by": "deterministic template (model stated a number not in the record)", "facts": f}
    if contradicts(got["text"], f):
        return {"text": plain, "by": "deterministic template (model said commands ran; none did)", "facts": f}
    return {"text": got["text"], "by": f"model ({got['label'] or got['tier']})", "facts": f}

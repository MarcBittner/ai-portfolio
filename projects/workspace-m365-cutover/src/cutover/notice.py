"""The message a person gets before their move. A model may word it; the facts are checked."""

import json
import os
import re
import urllib.request

from .data import BY_ID
from .plan import findings, waves

SYSTEM = "You write short, plain notices from an IT manager to a colleague. No greetings beyond the first name."


def facts(user: str, fixed: set[str], size: int, night_gb: int) -> dict:
    p = BY_ID[user]
    plan = waves(fixed, size, night_gb)
    wave = next((w for w in plan["waves"] if any(x["id"] == user for x in w["people"])), None)
    todo = [f["fix"] for f in findings(fixed) if f["owner"] == user and not f["fixed"]]
    return {"first": p.name.split()[0], "email": p.email, "night": wave["night"] if wave else None, "todo": todo}


def template(f: dict) -> str:
    when = (f"Your mail, calendar and files move to Microsoft 365 on the night of {f['night']}."
            if f["night"] else "Your move to Microsoft 365 is not booked yet, because something has to be fixed first.")
    body = [f"{f['first']},", "", when, f"Your address stays {f['email']}."]
    if f["todo"]:
        body += ["", "Before then, with IT:", *[f"- {t}" for t in f["todo"]]]
    body += ["", "Keep your authenticator app on your phone. Reply to this message if anything is missing afterwards.", "IT"]
    return "\n".join(body)


def problems(text: str, f: dict) -> list[str]:
    bad = []
    if f["email"] not in text:
        bad.append("address missing")
    if f["night"] and f["night"] not in text:
        bad.append("move night missing")
    allowed = set(re.findall(r"\d+", json.dumps(f) + " 365"))
    extra = sorted(set(re.findall(r"\d+", text)) - allowed)
    if extra:
        bad.append("numbers not in the facts: " + ", ".join(extra))
    if any(t not in text for t in f["todo"]):
        bad.append("a to-do is missing")
    if "http" in text:
        bad.append("contains a link")
    return bad


def _ask(prompt: str) -> tuple[str, str]:
    url = os.environ.get("LLM_GATEWAY_URL", "")
    if not url:
        return "", ""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        json.dumps({"messages": messages, "max_tokens": 220}).encode(),
        {"content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=25) as res:
        body = json.load(res)
    if body.get("x_tier") not in ("free", "fallback"):
        return "", ""
    return body["choices"][0]["message"]["content"].strip(), body["model"]


def draft(user: str, fixed: set[str], size: int, night_gb: int, ask=_ask) -> dict:
    f = facts(user, fixed, size, night_gb)
    prompt = ("Rewrite this notice in a friendly, plain voice. Keep the date, the address and each line "
              "starting with a dash exactly as written. Add no dates, numbers or links.\n\n" + template(f))
    try:
        text, model = ask(prompt)
    except (OSError, ValueError, KeyError, IndexError):
        text, model = "", ""
    if not text:
        return {"text": template(f), "source": "template", "note": "No model answered, so this is the fixed template."}
    bad = problems(text, f)
    if bad:
        return {"text": template(f), "source": "template",
                "note": f"A model draft was rejected ({'; '.join(bad)}). This is the fixed template."}
    return {"text": text, "source": model, "note": "Model draft. Address, date, to-dos, numbers and links were checked. Read it before sending."}

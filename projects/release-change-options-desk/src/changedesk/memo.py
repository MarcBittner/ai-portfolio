"""Client decision note. A model may write the opening; code writes the figures and a named person approves it."""

from __future__ import annotations

import json
import os
import re
import urllib.request

SYSTEM = (
    "You are a delivery lead opening a decision note to a client executive. Write two or three short, plain sentences: "
    "what changed, what you recommend and what it costs them in features or waiting. The dates and amounts are added "
    "below your text by the system, so write no digits at all. Do not claim anything is on time or unchanged unless "
    "releases_late is empty. Use only the facts given."
)
REASSURING = re.compile(r"no (?:change|delay|impact)|on (?:time|schedule|track)|unaffected|unchanged", re.IGNORECASE)
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def usd(n: float) -> str:
    return f"-${abs(n):,.0f}" if n < 0 else f"${n:,.0f}"


def facts(analysis: dict, key: str) -> dict:
    o = next(o for o in analysis["options"] if o["key"] == key)
    m = o["money"]
    return {
        "what_changed": analysis["changes"] or ["nothing"],
        "option": o["title"],
        "release_dates": {f"{r['id']} {r['name']}": r["date"] for r in o["releases"]},
        "committed_dates": {r["id"]: r["committed_date"] for r in o["releases"]},
        "effect_on_users": o["users"],
        "change_order_to_client": usd(m["change_order"]),
        "estimate_at_completion": usd(m["eac"]),
    }


def template(f: dict) -> str:
    dates = "; ".join(f"{name} on {day} (committed {f['committed_dates'][name.split()[0]]})"
                      for name, day in f["release_dates"].items())
    return (f"What changed: {'; '.join(f['what_changed'])}.\n"
            f"Recommendation: {f['option']}.\n"
            f"Dates: {dates}.\n"
            f"Users: {f['effect_on_users']}\n"
            f"Cost: change order to you {f['change_order_to_client']}.\n"
            "Please confirm this option or tell us which date matters most.")


def problems(text: str, f: dict) -> list[str]:
    source = json.dumps(f)
    allowed = {n.replace(",", "").rstrip(".") for n in NUMBER.findall(source)}
    allowed |= {n.lstrip("0") or "0" for n in allowed}
    wrong = sorted({n for n in NUMBER.findall(text)
                    if (n.replace(",", "").rstrip(".").lstrip("0") or "0") not in allowed})
    out = [f"{n} is not a figure in this plan." for n in wrong]
    for release, day in f["release_dates"].items():
        if day not in text and day.lstrip("0") not in text:
            out.append(f"The date for {release} ({day}) is missing.")
    return out


def brief(f: dict) -> dict:
    late = [name for name, day in f["release_dates"].items() if day != f["committed_dates"][name.split()[0]]]
    return {
        "what_changed": [re.sub(r" (?:\d+ weeks|(?:in )?weeks \d+ to \d+)", "", c) for c in f["what_changed"]],
        "recommendation": f["option"],
        "releases_late": [name.split(" ", 1)[1] for name in late],
        "effect_on_users": re.sub(r"\bR\d\b", "a later release", f["effect_on_users"]),
        "client_pays_more": f["change_order_to_client"] != usd(0),
    }


def opening_problems(text: str, f: dict) -> list[str]:
    out = []
    if NUMBER.search(re.sub(r"\b[A-Z]+\d+\b", "", text)):
        out.append("It states figures; only the system writes those.")
    if brief(f)["releases_late"] and REASSURING.search(text):
        out.append("It says nothing changes although a release is late.")
    return out


def ask_model(f: dict, visitor: str) -> str:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(brief(f))}],
            "max_tokens": 400}
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.loads(resp.read())["choices"][0]["message"]["content"].strip()


def draft(f: dict, visitor: str) -> dict:
    figures = template(f)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": figures, "source": "Standard template (no model is connected).", "rejected": []}
    try:
        opening = ask_model(f, visitor)
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return {"text": figures, "source": "Standard template (the model did not answer).", "rejected": []}
    bad = opening_problems(opening, f) if opening else ["It was empty."]
    if bad:
        return {"text": figures, "source": "Standard template (the model's opening failed its check).", "rejected": bad}
    return {"text": f"{opening}\n\n{figures}",
            "source": "Opening written by a model and checked. Dates and amounts written by the system.", "rejected": []}

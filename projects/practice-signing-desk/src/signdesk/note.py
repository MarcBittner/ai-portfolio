"""The Monday note to the sales lead. A model may word it; code holds it to the plan."""
from __future__ import annotations

import json
import re
from collections.abc import Callable

from . import model
from .advice import advise
from .practice import Practice

SYSTEM = ("You write a short note from the head of a technology practice to the sales lead. Reply with JSON only: "
          '{"sign": "<which proposals to close now, each with its start as (week N)>", '
          '"not_now": "<which proposals to hold or reprice, and why>"}. '
          "Use each proposal name exactly as given. Use only the numbers given. Under 120 words in all.")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUMBER.findall(text)}


def fault(raw: str, deals: list[dict], given: str) -> tuple[dict | None, str]:
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        d = json.loads(m[0]) if m else None
    except ValueError:
        d = None
    if not isinstance(d, dict) or not isinstance(d.get("sign"), str) or not isinstance(d.get("not_now"), str):
        return None, "it was not in the agreed form"
    parts = {k: " ".join(d[k].split()) for k in ("sign", "not_now")}
    for x in deals:
        here, there = ("sign", "not_now") if x["decision"] in ("sign", "signed") else ("not_now", "sign")
        if x["name"].lower() in parts[there].lower():
            return None, f"it put {x['name']} on the wrong side"
        at = parts[here].lower().find(x["name"].lower())
        if at < 0:
            return None, f"it left out {x['name']}"
        week = re.search(r"week (\d+)", parts[here][at:], re.I)
        if here == "sign" and (not week or int(week[1]) != x["start"]):
            return None, f"it gave {x['name']} the start week {week[1] if week else 'nowhere'}, the plan says {x['start']}"
    extra = _numbers(" ".join(parts.values())) - _numbers(given)
    if extra:
        return None, f"it used a number that is not in the plan: {', '.join(f'{float(n):,.10g}' for n in sorted(extra))}"
    return parts, ""


def by_rules(deals: list[dict]) -> dict:
    go = [d for d in deals if d["decision"] == "sign"]
    old = [d for d in deals if d["decision"] == "signed"]
    no = [d for d in deals if d["decision"] in ("hold", "reprice")]
    sign = "Please close: " + "; ".join(f"{d['name']} (week {d['start']}), ${d['fee']:,.0f}" for d in go) + "." if go else \
        "Close nothing new this week."
    if old:
        sign += " Already signed: " + "; ".join(f"{d['name']} (week {d['start']})" for d in old) + "."
    return {"sign": sign, "not_now": " ".join(f"{d['name']}: {d['reason']}" for d in no) or "Nothing is on hold."}


def write_note(p: Practice, chat: Callable | None = None, visitor: str = "") -> dict:
    a = advise(p)
    plain = by_rules(a["deals"])
    if chat is None:
        return {**plain, "source": "rules", "note": "No model address is set."}
    given = "\n".join(f"- {d['name']}: {d['decision']}"
                      + (f", start week {d['start']}, fee ${d['fee']:,.0f}" if d["start"] else "") + f". {d['reason']}"
                      for d in a["deals"])
    try:
        raw, label = chat(SYSTEM, f"The plan:\n{given}", visitor)
    except model.Unavailable:
        return {**plain, "source": "rules", "note": "The model did not answer."}
    good, why = fault(raw, a["deals"], given)
    if good is None:
        return {**plain, "source": "rules", "note": f"The model's note was refused: {why}."}
    return {**good, "source": "model", "note": label}

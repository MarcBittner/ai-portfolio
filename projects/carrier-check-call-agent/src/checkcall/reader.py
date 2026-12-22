"""Turns what a dispatcher said into fields. Rules read first; a model is asked only for what they miss."""
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta

from checkcall.geo import CITIES, find_city

SYSTEM = ('You read a truck dispatcher\'s reply to a check call. Return JSON only: {"city": "City, ST" or "", '
          '"eta": "YYYY-MM-DD HH:MM" or "", "load": "LD-1234" or ""}. "city" is where the truck is now. '
          '"eta" is when it will arrive at the destination. Use "" for anything the reply does not say.')

TIME = re.compile(r"\b(?:(tomorrow|today|tonight)\s*(?:at|around|by)?\s*)?(\d{1,2})(?::(\d\d))?\s*([ap])\.?m\b\.?"
                  r"(?:\s*(tomorrow|today|tonight))?", re.IGNORECASE)
IN_HOURS = re.compile(r"\bin (?:about )?(\d{1,3}) (?:hours|hrs)\b", re.IGNORECASE)
HAS_TIME = re.compile(r"\d\s*[ap]\.?m|\d:\d\d|\b(?:noon|midnight|hours?|hrs|o'clock)\b", re.IGNORECASE)


def by_rules(text: str, now: datetime, destination: str = "") -> dict:
    eta = None
    if m := IN_HOURS.search(text):
        eta = now + timedelta(hours=int(m[1]))
    elif (m := TIME.search(text)) and 1 <= int(m[2]) <= 12 and int(m[3] or 0) < 60:
        hour = int(m[2]) % 12 + (12 if m[4].lower() == "p" else 0)
        eta = now.replace(hour=hour, minute=int(m[3] or 0))
        if (m[1] or m[5] or "").lower() == "tomorrow":
            eta += timedelta(days=1)
    load = re.search(r"\bLD-?(\d{4})\b", text, re.IGNORECASE)
    return {"city": find_city(text, destination), "eta": eta, "load": f"LD-{load[1]}" if load else ""}


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 120, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "user-agent": "carrier-check-call-agent"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def by_model(text: str, now: datetime, destination: str, chat) -> tuple[dict, str]:
    raw, label = chat(SYSTEM, f"Current time: {now:%A %Y-%m-%d %H:%M}\nDestination: {destination}\nReply: {text}")
    d = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    city = d.get("city") or ""
    # A model may only report a city the dispatcher actually named.
    if city not in CITIES or city.split(",")[0].lower() not in text.lower():
        city = ""
    eta = datetime.strptime(d["eta"], "%Y-%m-%d %H:%M") if d.get("eta") else None
    if eta and not HAS_TIME.search(text):
        eta = None
    load = str(d.get("load") or "").upper()
    if load.removeprefix("LD-") not in text:
        load = ""
    return {"city": city, "eta": eta, "load": load}, label


def read(text: str, now: datetime, destination: str = "", chat=None) -> tuple[dict, str]:
    chat = chat or (gateway if os.environ.get("LLM_GATEWAY_URL") else None)
    got = by_rules(text, now, destination)
    if chat and not (got["city"] and got["eta"]):
        try:
            more, label = by_model(text, now, destination, chat)
            # Rules win where they found something: small models get "tomorrow" wrong.
            filled = {key: got[key] or more[key] for key in got}
            return filled, f"rules, gaps checked by {label.split(' (')[0]}"
        except (OSError, RuntimeError, KeyError, ValueError, TypeError, AttributeError):
            pass
    return got, "rules reader"

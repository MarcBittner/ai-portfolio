"""A plain-language contact request becomes typed fields. The model proposes; every field must be in the text."""
import json
import re

from . import data

SYSTEM = ('Extract a satellite downlink request. Reply with JSON only: '
          '{"satellite":"XXX-0","band":"X or S","volume_gb":number,"deadline":"HH:MM","priority":"urgent or routine"}. '
          'Use null for anything the text does not say.')

SAT = re.compile(r"\b([A-Z]{3}-\d)\b", re.I)
VOLUME = re.compile(r"(\d+(?:\.\d+)?)\s*(GB|MB)\b", re.I)
DEADLINE = re.compile(r"\b(?:by|before)\s+(\d{1,2}):(\d{2})\b", re.I)
BAND = re.compile(r"\b([XS])[- ]band\b", re.I)
URGENT = re.compile(r"\b(urgent|asap|priority|as soon as possible|emergency)\b", re.I)


def rules(text: str) -> dict:
    sat, vol, dead, band = SAT.search(text), VOLUME.search(text), DEADLINE.search(text), BAND.search(text)
    volume = None
    if vol:
        volume = float(vol[1]) / (1000 if vol[2].upper() == "MB" else 1)
    deadline = None
    if dead and int(dead[1]) < 24 and int(dead[2]) < 60:
        deadline = int(dead[1]) * 60 + int(dead[2])
    return {"satellite": sat[1].upper() if sat else None, "band": band[1].upper() if band else None,
            "volume_gb": volume, "deadline": deadline, "priority": "urgent" if URGENT.search(text) else "routine"}


def from_model(reply: str) -> dict:
    m = re.search(r"\{.*?\}", reply, re.S)
    if not m:
        raise ValueError("model reply held no JSON object")
    d = json.loads(m[0])
    out = {"satellite": str(d["satellite"]).upper() if d.get("satellite") else None,
           "band": str(d["band"]).upper()[:1] if d.get("band") else None,
           "volume_gb": None, "deadline": None, "priority": d.get("priority")}
    if isinstance(d.get("volume_gb"), int | float):
        out["volume_gb"] = float(d["volume_gb"])
    t = re.fullmatch(r"(\d{1,2}):(\d{2})", str(d.get("deadline") or ""))
    if t:
        out["deadline"] = int(t[1]) * 60 + int(t[2])
    return out


def reconcile(proposed: dict, text: str) -> tuple[dict, list[str]]:
    """The text wins: a model field that disagrees with what the text says is replaced and reported."""
    truth = rules(text)
    corrections = []
    for field, value in truth.items():
        got = proposed.get(field)
        if got != value:
            shown = data.hhmm(got) if field == "deadline" and isinstance(got, int) else got
            corrections.append(f"{field}: model said {shown!r}, not supported by the request text")
    return truth, corrections


def problems(req: dict, mission: str) -> list[str]:
    out = []
    if not req["satellite"]:
        out.append("Name the satellite.")
    elif req["satellite"] not in data.MISSIONS[mission]["satellites"]:
        # Same answer for another tenant's satellite and a made-up one, so the API does not reveal who owns what.
        out.append(f"No satellite {req['satellite']} in this mission.")
    if not req["volume_gb"] or req["volume_gb"] <= 0:
        out.append("State how much data to bring down (GB or MB).")
    if req["deadline"] is None:
        out.append("State a deadline, for example 'by 07:00'.")
    return out

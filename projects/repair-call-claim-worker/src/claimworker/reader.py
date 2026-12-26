"""Turns a call into claim fields. The model may propose; the words of the call decide."""
import http.client
import json
import os
import re
import time
import urllib.request

from .sample import PARTS, part_in

FIELDS = ("contract", "vin8", "repair_order", "odometer", "labor_rate", "cause", "work_started")
CAUSES = ("failed", "sludge", "overheated", "collision")
HEDGE = re.compile(r"\b(about|around|roughly|nearly|almost|over|under|maybe|think|guess|approximately|something)\b", re.IGNORECASE)
MILES = re.compile(r"(?<![\d$.,])(\d{1,3},\d{3}|\d{5,6})(?![\d,]*\d|\.\d)")
HOURS = re.compile(r"(\d+(?:\.\d+)?) hours?", re.IGNORECASE)
PRICE = re.compile(r"\$(\d[\d,]*\.\d\d)")
CACHE: dict[str, tuple[dict, str]] = {}
WAIT_SECONDS, PAUSE_SECONDS = 15, 60
down_until = 0.0


class Mismatch(Exception):
    """The model said something the call does not."""

SYSTEM = f"""You read a call between a claims worker and a repair shop. Reply with one JSON object only:
{{"contract": "VSC-12345", "vin8": "last eight of the VIN", "repair_order": "digits", "odometer": whole miles,
"labor_rate": dollars per hour, "cause": one of {list(CAUSES)}, "work_started": true or false,
"quotes": {{"contract": "...", "vin8": "...", and so on for each field}},
"lines": [{{"part": one of {list(PARTS)}, "hours": number, "price": dollars, "quote": "..."}}]}}
Each quote is the shop's full sentence, copied exactly. List every part the shop asks for, also ones that may not be
covered. Use null for anything the shop did not say, and for a mileage that is rough or uncertain."""


def _cents(text: str) -> int:
    return int(text.replace(",", "").replace(".", ""))


def _shop(turns: list[dict]) -> list[str]:
    return [s for t in turns if t["who"] == "Shop" for s in re.split(r"(?<=[.?!])\s+", t["text"])]


def _priced(sentences: list[str]) -> list[dict]:
    out = []
    for s in sentences:
        hours, price = HOURS.search(s), PRICE.search(s)
        if hours and price:
            out.append({"part": part_in(s), "hours": float(hours[1]), "price": _cents(price[1]), "quote": s,
                        "inferred": False})
    return out


def by_rules(turns: list[dict]) -> dict:
    said = _shop(turns)
    r: dict = dict.fromkeys(FIELDS)
    quotes: dict[str, str] = {}
    patterns = {"contract": r"\b(VSC-\d{5})\b", "vin8": r"\bVIN ending (\w{8})\b", "repair_order": r"\brepair order (\d+)",
                "labor_rate": r"\blabor rate is \$([\d,]+\.\d\d)"}
    for s in said:
        for field, pattern in patterns.items():
            if m := re.search(pattern, s, re.IGNORECASE):
                r[field], quotes[field] = _cents(m[1]) if field == "labor_rate" else m[1], s
        if re.search(r"\b(mileage|miles|odometer)\b", s, re.IGNORECASE) and (m := MILES.search(s)):
            # A later exact reading replaces a rough one, never the other way round.
            if not HEDGE.search(s):
                r["odometer"], quotes["odometer"] = int(m[1].replace(",", "")), s
            elif r["odometer"] is None:
                quotes["odometer"] = s
        cause = next((c for c in CAUSES[1:] if re.search(rf"\b{c}", s, re.IGNORECASE)), None)
        if cause or (r["cause"] is None and re.search(r"\bfailed\b", s, re.IGNORECASE)):
            r["cause"], quotes["cause"] = cause or "failed", s
        if re.search(r"\b(not yet|not started|nothing is apart)\b", s, re.IGNORECASE):
            r["work_started"], quotes["work_started"] = False, s
        elif re.search(r"\balready (done|replaced|finished|started|fitted)\b", s, re.IGNORECASE):
            r["work_started"], quotes["work_started"] = True, s
    return r | {"quotes": quotes, "lines": _priced(said)}


def _checked(data: dict, turns: list[dict]) -> dict:
    """The model's reading in our own form, or Mismatch with what is wrong with it."""
    if not isinstance(data, dict):
        raise Mismatch("it is not a claim")
    said, base = _shop(turns), by_rules(turns)
    quotes = data.get("quotes") if isinstance(data.get("quotes"), dict) else {}

    def sentence(quote) -> str:
        found = next((s for s in said if isinstance(quote, str) and len(quote) > 5 and quote in s), None)
        if not found:
            raise Mismatch("a quote is not in the call")
        return found

    r, kept = {}, dict(base["quotes"])
    for f in FIELDS:
        value = data.get(f)
        if f == "labor_rate" and value is not None:
            value = _number(value, 100)
        if f == "odometer" and value is not None:
            value = _number(value, 1)
        if base[f] is not None and (value != base[f] or type(value) is not type(base[f])):
            raise Mismatch(f"{f.replace('_', ' ')} differs from the words of the call")
        if value is not None:
            s = kept[f] = sentence(quotes.get(f))
            if base[f] is None:
                exact = f == "odometer" and not HEDGE.search(s) and f"{value:,}" in [m[1] for m in MILES.finditer(s)]
                if not exact:
                    raise Mismatch(f"{f.replace('_', ' ')} was not clearly said")
        r[f] = value

    lines = data.get("lines")
    if not isinstance(lines, list) or not all(isinstance(x, dict) for x in lines) or len(lines) != len(base["lines"]):
        raise Mismatch("the repair lines do not match the call")
    by_quote = {sentence(x.get("quote")): x for x in lines}
    out = []
    for want in base["lines"]:
        x = by_quote.get(want["quote"])
        if x is None or (_number(x.get("price"), 100), _number(x.get("hours"), 100)) != (
                want["price"], round(want["hours"] * 100)):
            raise Mismatch("a repair line differs from the words of the call")
        part = x.get("part")
        if part is not None and (not isinstance(part, str) or part not in PARTS):
            raise Mismatch("a part is not in the catalog")
        if want["part"] and part != want["part"]:
            raise Mismatch("a part differs from the words of the call")
        out.append(want | {"part": part, "inferred": want["part"] is None and part is not None})
    return r | {"quotes": kept, "lines": out}


def _number(value, scale: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int | float) or not 0 <= value < 10_000_000:
        raise Mismatch("a number is not a number")
    return round(value * scale)


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 1200, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "user-agent": "repair-call-claim-worker"})
    with urllib.request.urlopen(req, timeout=WAIT_SECONDS) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def read(turns: list[dict], chat=gateway) -> dict:
    global down_until
    note = "No language model is connected"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        prompt = "\n".join(f"{t['who']}: {t['text']}" for t in turns)
        try:
            if prompt not in CACHE:
                if chat is gateway and time.monotonic() < down_until:
                    raise RuntimeError("no answer a moment ago")
                text, label = chat(SYSTEM, prompt)
                found = re.search(r"\{.*\}", text, re.DOTALL)
                CACHE[prompt] = _checked(json.loads(found[0]) if found else None, turns), label
            reading, label = CACHE[prompt]
            return {"reading": reading, "source": "model", "label": label,
                    "note": "Its numbers and quotes were checked against the shop's words"}
        except json.JSONDecodeError:
            note = "Model reading rejected: it is not valid JSON"
        except (OSError, http.client.HTTPException):
            # An address that just failed is left alone for a while, so that not every press waits for it.
            down_until = time.monotonic() + PAUSE_SECONDS
            note = "Model unavailable"
        except (RuntimeError, KeyError, IndexError, TypeError, AttributeError, ValueError):
            note = "Model unavailable"
        except Mismatch as e:
            note = f"Model reading rejected: {e}"
    return {"reading": by_rules(turns), "source": "rules", "label": "written rules", "note": note}

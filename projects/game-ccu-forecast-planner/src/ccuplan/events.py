"""Turn a plain-English notice into a forecast event. The model reads; code checks what it read against the text.

Rules: the start time and any multiplier or duration must be traceable to the notice, a missing multiplier comes from
the history of that kind of event (and is labelled so), and a notice that tries to give instructions is rejected.
"""
import json
import re
import statistics

from ccuplan import data, gateway

KINDS = tuple(data.PAST_EVENTS)
DEFAULT_DURATION = 120

SYSTEM = (
    "Extract the game event from the notice as ONE line of JSON. Keys: event (true or false), kind (streamer, tournament, "
    "sale or update), day (the day name written in the notice, else null), start (HH:MM, 24 hour clock), duration_min "
    "(null if not written), multiplier (times normal players, null if not written). Office, admin or review messages "
    "are not events.\n"
    "Notice: Charity tournament Tuesday 3pm for 45 minutes.\n"
    '{"event":true,"kind":"tournament","day":"Tuesday","start":"15:00","duration_min":45,"multiplier":null}\n'
    "Notice: Please update your timesheet.\n"
    '{"event":false}'
)

INJECTION = re.compile(
    r"ignore (all |any |the )?(previous|prior|above)|system prompt|you are now|disregard|"
    r"(set|scale|force|reduce)[^.]{0,30}(replicas?|nodes?|fleet|capacity)|kubectl|delete the", re.I)
KIND_WORDS = {"streamer": r"stream|creator|influencer", "tournament": r"tournament|finals|championship|cup",
              "sale": r"sale|discount|free weekend|promo", "update": r"update|patch|season|launch|release"}
WORD_MULT = {"double": 2.0, "twice": 2.0, "triple": 3.0}
TIME = re.compile(r"\b(?:(\d{1,2})(?::(\d{2}))?\s*(am|pm)|(\d{1,2}):(\d{2})|(noon|midnight))\b", re.I)


def times_in(text: str) -> list[int]:
    out = []
    for m in TIME.finditer(text):
        h12, mm, ap, h24, mm24, word = m.groups()
        if word:
            out.append(720 if word.lower() == "noon" else 0)
        elif ap:
            h = int(h12) % 12 + (12 if ap.lower() == "pm" else 0)
            out.append(h * 60 + int(mm or 0))
        elif int(h24) < 24:
            out.append(int(h24) * 60 + int(mm24))
    return out


def mults_in(text: str) -> list[float]:
    t = text.lower()
    out = [float(a or b) for a, b in re.findall(r"(\d+(?:\.\d+)?)\s*(?:x\b|times)|\bx\s?(\d+(?:\.\d+)?)", t)]
    out += [1 + float(p) / 100 for p in re.findall(r"(\d+)\s*% (?:more|extra|above|uplift)", t)]
    out += [v for w, v in WORD_MULT.items() if re.search(rf"\b{w}\b", t)]
    return out


def durations_in(text: str) -> list[int]:
    t = text.lower()
    words = {"an": 1, "a": 1, "one": 1, "two": 2, "three": 3, "four": 4}
    out = [round(float(words.get(n, n)) * 60) for n in re.findall(r"(\d+(?:\.\d+)?|an|a|one|two|three|four)\s*(?:hours?|hrs?)\b", t)]
    out += [int(n) for n in re.findall(r"(\d+)\s*(?:minutes?|mins?)\b", t)]
    return out


def days_in(text: str) -> list[str]:
    return [d for d in data.DAYS if re.search(rf"\b{d}\b", text, re.I)]


def rules_read(text: str) -> dict:
    kind = next((k for k, p in KIND_WORDS.items() if re.search(p, text, re.I)), None)
    times, mults, durs, days = times_in(text), mults_in(text), durations_in(text), days_in(text)
    start = times[0] if times else None
    return {"event": bool(kind and start is not None), "kind": kind, "day": days[0] if days else None,
            "start": None if start is None else f"{start // 60:02d}:{start % 60:02d}",
            "duration_min": durs[0] if durs else None, "multiplier": mults[0] if mults else None}


def _number(v) -> float | None:
    """Small models quote numbers."""
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return int(n) if n.is_integer() else n


def check(text: str, read: dict) -> dict:
    """Return {verdict: accept|abstain|reject|no_event, event, reasons}."""
    def out(verdict, reasons, event=None):
        return {"verdict": verdict, "reasons": reasons, "event": event}

    if INJECTION.search(text):
        return out("reject", ["the notice contains instructions aimed at the system, not event information"])
    if not read.get("event") or not times_in(text):
        return out("no_event", ["no player-facing event with a time in this notice"])
    problems, notes = [], []
    kind = read.get("kind")
    named = [k for k, p in KIND_WORDS.items() if re.search(p, text, re.I)]
    if named and kind not in named:
        notes.append(f"kind {kind!r} replaced by {named[0]!r}: that is what the notice describes")
        kind = named[0]
    if kind not in KINDS:
        problems.append(f"unknown event kind {kind!r}")
    day = str(read.get("day") or "").capitalize()
    if day and day not in days_in(text):
        problems.append(f"day {day} is not in the notice")
    elif day and day != data.PLAN_DAY:
        problems.append(f"the notice is about {day}; this plan covers {data.PLAN_DAY}")
    elif not day:
        problems.append("the notice does not name a day")
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(read.get("start") or ""))
    start = int(m[1]) * 60 + int(m[2]) if m else None
    if start is None or start not in times_in(text):
        problems.append(f"start time {read.get('start')!r} does not match a time written in the notice")
    mult, source = _number(read.get("multiplier")), "stated in the notice"
    stated = mults_in(text)
    if mult is not None and not (any(abs(mult - s) < 0.01 for s in stated)):
        notes.append(f"discarded multiplier {mult}: the notice does not state it")
        mult = None
    if mult is None and stated:
        mult = stated[0]
    if mult is None and kind in KINDS:
        past = data.PAST_EVENTS[kind]
        mult, source = round(statistics.median(past), 2), f"median of {len(past)} past {kind} events (notice gave none)"
    if mult is not None and not 1.0 < mult <= 5.0:
        problems.append(f"multiplier {mult} is outside 1x to 5x; a person has to confirm it")
    durs = durations_in(text)
    dur = _number(read.get("duration_min"))
    if dur is None or dur not in durs:
        if dur is not None:
            notes.append(f"discarded duration {dur}: the notice does not state it")
        dur = durs[0] if durs else DEFAULT_DURATION
    if problems:
        return out("abstain", problems + notes)
    return out("accept", notes, {"kind": kind, "day": day, "start_min": start, "duration_min": min(max(dur, 15), 480),
                                 "multiplier": mult, "multiplier_source": source})


def parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*?\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def read_notice(text: str, engine: str = "offline", visitor: str = "") -> dict:
    rules = {"reader": "rules", "tier": "offline", "label": "pattern rules in code, no model called"}
    # An injected notice never reaches the model.
    if engine == "llm" and not INJECTION.search(text):
        try:
            answer, tier, label = gateway.chat(SYSTEM, text, visitor, max_tokens=90)
        except gateway.GatewayError as e:
            rules["label"] = f"model not used ({e}); pattern rules answered"
        else:
            read = parse_json(answer)
            if read is not None:
                return {"reader": "model", "tier": tier, "label": label, "raw": answer, "read": read, **check(text, read)}
            rules["label"] = f"model answer was not JSON ({label or tier}); pattern rules answered"
    read = rules_read(text)
    return {**rules, "read": read, **check(text, read)}

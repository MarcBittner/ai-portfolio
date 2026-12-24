"""Reads one "shall" sentence into the numbers and clauses a test has to prove."""
import re
from dataclasses import dataclass


class Unclear(ValueError):
    """The text cannot be tested as written; the message says what is missing."""


@dataclass(frozen=True)
class Reading:
    kind: str
    numbers: dict[str, int]
    subject: str = ""
    clauses: frozenset[str] = frozenset()
    meaning: str = ""


WORDS = {w: str(i) for i, w in enumerate(
    ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"], start=1)}
VAGUE = r"\b(quickly|promptly|soon|timely|immediately|rapidly|fast|adequate\w*|"  \
        r"sufficient\w*|reasonabl\w+|appropriate\w*)\b"
NOT_A_NAME = {"INVALID", "VALID", "FULL", "OK", "CPU", "MS", "ID"}
MS = r"(\d+) ms\b"


def _to_ms(m: re.Match) -> str:
    value = float(m[1]) * (1000 if m[2].lower().startswith("s") else 1)
    if abs(value - round(value)) > 1e-9:
        raise Unclear(f"The bench clock steps in whole milliseconds, so {m[0]} cannot be checked.")
    return f"{round(value)} ms"


def _number(pattern: str, text: str) -> int | None:
    m = re.search(pattern, text, re.I)
    return int(m[1]) if m else None


def _missing(text: str, what: str) -> Unclear:
    vague = re.search(VAGUE, text, re.I)
    if vague:
        return Unclear(f'"{vague[0]}" cannot be measured. Say {what}.')
    return Unclear(f"There is no number to test against. Say {what}.")


def _within(name: str, value: int, low: int, high: int) -> int:
    if not low <= value <= high:
        raise Unclear(f"{name} must be between {low} and {high} on this bench, not {value}.")
    return value


def _subject(text: str, thing: str) -> str:
    for name in re.findall(r"\b[A-Z][A-Z0-9_]+\b", text):
        if name not in NOT_A_NAME:
            return name
    raise Unclear(f"Name the {thing} in capital letters, for example ATTITUDE or COMMAND.")


def read(text: str) -> Reading:
    text = " ".join(text.split())
    if not re.search(r"\bshall\b", text, re.I):
        raise Unclear('A requirement needs the word "shall".')
    text = re.sub(r"(\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|sec|seconds?)\b", _to_ms, text, flags=re.I)
    text = re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: WORDS[m[0].lower()], text, flags=re.I)
    low = text.lower()
    if "heartbeat" in low:
        return _takeover(text)
    if "queue" in low:
        return _queue(text)
    if "overrun" in low:
        return _overrun(text)
    if "invalid" in low:
        return _age(text)
    if "restart" in low and ("deadline" in low):
        return _misses(text)
    if "restart" in low:
        return _restart(text)
    raise Unclear("This bench knows six kinds of requirement: window overrun, missed deadlines, restart time, "
                  "message age, queue depth and standby takeover. This text matches none of them.")


def _age(text: str) -> Reading:
    at = _number(MS + r" (?:old )?or (?:older|more)", text) or _number(r"(?:at least|reaches) " + MS, text)
    over = _number(r"(?:older than|more than|exceeds|over|after) " + MS, text)
    if at is None and over is None:
        raise _missing(text, 'the age, for example "older than 100 ms"')
    last_valid = _within("The last valid age in ms", at - 1 if at is not None else over, 1, 5000)
    name = _subject(text, "message")
    return Reading("age", {"last_valid": last_valid}, name,
                   meaning=f"{name} is VALID at {last_valid} ms old and INVALID at {last_valid + 1} ms.")


def _queue(text: str) -> Reading:
    depth = _number(r"(\d+) (?:\w+ )?messages?", text)
    if depth is None:
        raise _missing(text, 'the depth, for example "hold 8 messages"')
    _within("The queue depth", depth, 2, 200)
    if not re.search(r"\b(refuse|reject|FULL)", text, re.I):
        raise Unclear(f"The text does not say what happens to message {depth + 1}. "
                      "Say that the queue shall refuse a further message with FULL.")
    order = bool(re.search(r"\border\b", text, re.I))
    name = _subject(text, "queue")
    meaning = f"{name} takes {depth} messages, answers FULL to message {depth + 1} and keeps the {depth} intact"
    return Reading("queue", {"depth": depth}, name, frozenset({"order"} if order else ()),
                   meaning + (", first in, first out." if order else "."))


def _overrun(text: str) -> Reading:
    limit = _number(r"(?:within|than|most|to) " + MS, text)
    if limit is None:
        raise _missing(text, 'how late the next partition may start, for example "no more than 2 ms late"')
    _within("The allowed delay in ms", limit, 1, 5)
    return Reading("overrun", {"limit": limit},
                   meaning=f"However long any partition overruns, the next one starts at most {limit} ms late.")


def _misses(text: str) -> Reading:
    n = _number(r"(\d+) (?:\w+ )?(?:missed deadlines|deadline misses|deadlines)", text)
    if n is None:
        raise _missing(text, 'how many misses, for example "3 consecutive missed deadlines"')
    _within("The number of misses", n, 2, 50)
    clauses = set()
    if re.search(r"consecutive|in a row", text, re.I):
        clauses.add("consecutive")
    if re.search(r"\bother partition", text, re.I):
        clauses.add("others")
    how = "in a row, and one met deadline starts the count again" if "consecutive" in clauses \
        else "in total, even with met deadlines in between"
    return Reading("misses", {"misses": n}, clauses=frozenset(clauses),
                   meaning=f"The restart comes at miss {n}, counted {how}."
                   + (" Every other partition keeps running." if "others" in clauses else ""))


def _restart(text: str) -> Reading:
    limit = _number(r"(?:within|than|most) " + MS, text)
    if limit is None:
        raise _missing(text, 'the restart time, for example "running again within 60 ms"')
    _within("The restart time in ms", limit, 1, 5000)
    return Reading("restart", {"limit": limit},
                   meaning=f"The partition really restarts, and is RUNNING {limit} ms after the command.")


def _takeover(text: str) -> Reading:
    found = [int(n) for n in re.findall(MS, text, re.I)]
    if not found:
        raise _missing(text, 'the earliest and the latest time, for example "between 250 ms and 300 ms"')
    if len(found) != 2 or found[0] > found[1]:
        raise Unclear('Give the earliest and then the latest time, for example "between 250 ms and 300 ms". '
                      "Without the earliest time, a takeover after every short gap would be allowed.")
    _within("The earliest time in ms", found[0], 2, 5000)
    _within("The latest time in ms", found[1], 2, 5000)
    return Reading("takeover", {"earliest": found[0], "latest": found[1]},
                   meaning=f"PRIMARY is still in control {found[0] - 1} ms after the last heartbeat, "
                   f"STANDBY is in control after {found[1]} ms.")

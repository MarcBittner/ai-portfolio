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
NOT_A_NAME = {"INVALID", "VALID", "FULL", "OK", "CPU", "MS", "ID", "FIFO"}
# A denial that says the same as what the bench already checks for that kind.
SAME_BY_DENIAL = {
    "misses": r"shall (?:not|never) restart any other partitions?",
    "overrun": r"shall (?:not|never) start (?:more|later) than",
    "queue": r"shall (?:not|never) (?:overwrite|lose|damage)",
    "takeover": r"shall (?:not|never) take (?:control|over) (?:before|until|earlier than|sooner than)",
}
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
    if re.search(r"\d", text):
        return Unclear(f"The bench cannot tell which limit the number sets. Say {what}.")
    return Unclear(f"There is no number to test against. Say {what}.")


def _within(name: str, value: int, low: int, high: int) -> int:
    if not low <= value <= high:
        raise Unclear(f"{name} must be between {low} and {high} on this bench, not {value}.")
    return value


def _subject(text: str, thing: str) -> str:
    for name in re.findall(r"\b[A-Z][A-Z0-9_]+\b(?!-\d)", text):
        if name not in NOT_A_NAME:
            return name
    raise Unclear(f"Name the {thing} in capital letters, for example ATTITUDE or COMMAND.")


def _at_most(text: str) -> int | None:
    """The last allowed value. "Less than 60 ms" allows 59."""
    allowed = _number(r"(?:\b(?:no|not) (?:more|later|longer|greater) than|\bwithin|\bat most|\bup to) " + MS, text)
    if allowed is not None:
        return allowed
    first_wrong = _number(r"(?<!\bno )(?<!\bnot )\b(?:(?:less|earlier|sooner|shorter) than|under) " + MS, text)
    return None if first_wrong is None else first_wrong - 1


def read(text: str) -> Reading:
    text = " ".join(text.split())
    if not re.search(r"\bshall\b", text, re.I):
        raise Unclear('A requirement needs the word "shall".')
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"\bone(?= (?:ms|milliseconds?|s|sec|seconds?)\b)", "1", text, flags=re.I)
    text = re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: WORDS[m[0].lower()], text, flags=re.I)
    text = re.sub(r"\b(\d+(?:\.\d+)?)( and | to )(?=\d+(?:\.\d+)?\s*(ms|milliseconds?|s|sec|seconds?)\b)", r"\1 \3\2",
                  text, flags=re.I)
    text = re.sub(r"(\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|sec|seconds?)\b", _to_ms, text, flags=re.I)
    low = text.lower()
    if "heartbeat" in low:
        reading = _takeover(text)
    elif "queue" in low:
        reading = _queue(text)
    elif "overrun" in low:
        reading = _overrun(text)
    elif "invalid" in low:
        reading = _age(text)
    elif "restart" in low and "deadline" in low:
        reading = _misses(text)
    elif "restart" in low:
        reading = _restart(text)
    else:
        raise Unclear("This bench knows six kinds of requirement: window overrun, missed deadlines, restart time, "
                      "message age, queue depth and standby takeover. This text matches none of them.")
    _nothing_left_over(text, reading)
    return reading


def _nothing_left_over(text: str, r: Reading) -> None:
    """Refuses a text that says more than the reading holds, so a part of it is not silently left untested."""
    rest, same = re.subn(SAME_BY_DENIAL.get(r.kind, r"(?!)"), "", text, flags=re.I)
    denial = re.search(r"\bshall (?:not|never)\b|\bunless\b|\bexcept\b", rest, re.I)
    if denial:
        raise Unclear(f'The bench cannot read "{denial[0].lower()}" here. Say what the system shall do.')
    known = {*r.numbers.values(), r.numbers.get("depth", 0) + 1, r.numbers.get("last_valid", 0) + 1,
             r.numbers.get("limit", 0) + 1}
    for number in re.findall(r"(?<![\w.-])\d+(?:\.\d+)?", text):
        if float(number) not in known:
            raise Unclear(f"The bench has no use for the number {number} in this text, so it would go untested. "
                          "Keep to one limit in one requirement.")
    may = {"queue": 2 + len(r.clauses)}.get(r.kind, 1)
    parts = len(re.findall(r"\bshall\b", rest, re.I))
    if parts > may:
        raise Unclear(f'This text has {parts + same} parts with "shall", and the bench can test only {may + same}. '
                      "Split it into two requirements.")


def _age(text: str) -> Reading:
    at = _number(MS + r" (?:old )?or (?:older|more)", text) \
        or _number(r"(?:\bat least|\breaches|\b(?:no|not) less than) " + MS, text)
    over = _number(r"(?<!\bno )(?<!\bnot )\b(?:older than|more than|greater than|exceeds|over|after) " + MS, text)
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
    open_end = re.search(r"\b(?:at least|(?:more|less|fewer) than) (?=\d)", text, re.I)
    if open_end:
        raise Unclear(f'"{open_end[0].strip()}" leaves the depth open. Give the exact number of messages.')
    if re.search(r"(?<!not )(?<!never )\boverwrit", text, re.I):
        raise Unclear("This bench knows only a queue that refuses a further message, not one that may overwrite.")
    if not re.search(r"\b(?:[Rr]efus|[Rr]eject|FULL\b)", text):
        raise Unclear(f"The text does not say what happens to message {depth + 1}. "
                      "Say that the queue shall refuse a further message with FULL.")
    if re.search(r"\b(?:reverse|any order|no order|regardless|last.in|LIFO|newest first|priority)\b", text, re.I):
        raise Unclear("This bench knows only one order of delivery: the order sent.")
    order = bool(re.search(r"\border\b|\bFIFO\b|\bfirst.in", text, re.I))
    name = _subject(text, "queue")
    meaning = f"{name} takes {depth} messages, answers FULL to message {depth + 1} and keeps the {depth} intact"
    return Reading("queue", {"depth": depth}, name, frozenset({"order"} if order else ()),
                   meaning + (", first in, first out." if order else "."))


def _overrun(text: str) -> Reading:
    limit = _at_most(text)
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
    open_end = re.search(r"\b(?:at least|(?:more|less|fewer) than) (?=\d)", text, re.I)
    if open_end:
        raise Unclear(f'"{open_end[0].strip()}" leaves the count open. Give the exact number of misses.')
    clauses = set()
    if re.search(r"consecutive|in a row", text, re.I) \
            and not re.search(r"non-?consecutive|\bnot (?:\w+ )?(?:consecutive|in a row)", text, re.I):
        clauses.add("consecutive")
    if re.search(r"\bother partition", text, re.I):
        if not re.search(r"\b(?:not|never|without) restart(?:ing)? (?:any |the )?other partition", text, re.I):
            raise Unclear('The bench cannot read this part about the other partition. '
                          'Say "shall not restart any other partition".')
        clauses.add("others")
    how = "in a row, and one met deadline starts the count again" if "consecutive" in clauses \
        else "in total, even with met deadlines in between"
    return Reading("misses", {"misses": n}, clauses=frozenset(clauses),
                   meaning=f"The restart comes at miss {n}, counted {how}."
                   + (" Every other partition keeps running." if "others" in clauses else ""))


def _restart(text: str) -> Reading:
    limit = _at_most(text)
    if limit is None:
        raise _missing(text, 'the restart time, for example "running again within 60 ms"')
    _within("The restart time in ms", limit, 1, 5000)
    return Reading("restart", {"limit": limit},
                   meaning=f"The partition really restarts, and is RUNNING {limit} ms after the command.")


def _takeover(text: str) -> Reading:
    if not re.search(MS, text):
        raise _missing(text, 'the earliest and the latest time, for example "between 250 ms and 300 ms"')
    pair = re.search(MS + r" (?:and|to) " + MS, text)
    if pair:
        first, last = int(pair[1]), int(pair[2])
    else:
        first = _number(r"\b(?:(?:no|not) (?:earlier|sooner|less) than|at least|"
                        r"not (?:take (?:control|over) )?(?:before|until)) " + MS, text)
        last = _at_most(text)
    if first is None or last is None or first > last:
        raise Unclear('Give the earliest and then the latest time, for example "between 250 ms and 300 ms". '
                      "Without the earliest time, a takeover after every short gap would be allowed.")
    _within("The earliest time in ms", first, 2, 5000)
    _within("The latest time in ms", last, 2, 5000)
    return Reading("takeover", {"earliest": first, "latest": last},
                   meaning=f"PRIMARY is still in control {first - 1} ms after the last heartbeat, "
                   f"STANDBY is in control after {last} ms.")

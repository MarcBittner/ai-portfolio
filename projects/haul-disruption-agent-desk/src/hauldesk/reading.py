"""Turns shift log lines into facts. A model or fixed rules may read; the same checks decide what counts."""

import re
from dataclasses import asdict, dataclass

from .site import CREW, ROADS, SHOVELS, TRUCKS, clock, minutes

STATES = ("down", "up", "closed", "open")


@dataclass(frozen=True)
class Line:
    number: int
    at: str
    text: str


@dataclass(frozen=True)
class Fact:
    line: int
    asset: str
    state: str
    until: str | None
    quote: str

    def view(self) -> dict:
        return asdict(self)


# "T01, 2 and 3" and "T5 to 7": numbers that belong to the name before them, but not "2 hours" or "15:20".
MORE = r"(?:\s*(?:,|and|&|-|to)\s*(?:and\s+)?0?\d{1,2}\b(?!\s*(?::|%|hours?|hrs?|h\b|min|m\b|km|t\b)))*"


def mentioned(text: str) -> list[str]:
    """Known equipment and roads a line talks about, however they are written."""
    found = []
    text = re.sub(r"\b([tsl])0?(\d{1,2})\s*(?:-|to)\s*\1(?=\d)", r"\1\2 to ", text, flags=re.IGNORECASE)
    for kind, first, more in re.findall(rf"(?<!')\b(trucks?|t|shovels?|s|loaders?|l)[\s-]?0?(\d{{1,2}})\b({MORE})", text, re.IGNORECASE):
        letter = kind[0].upper()
        numbers = [int(first)]
        for sign, number in re.findall(r"(-|to|,|and|&)\s*(?:and\s+)?(\d+)", more, re.IGNORECASE):
            numbers += range(numbers[-1] + 1, int(number) + 1) if sign.lower() in ("-", "to") else [int(number)]
        for number in numbers:
            name = f"T{number:02d}" if letter == "T" else f"{letter}{number}"
            if name in TRUCKS or name in SHOVELS:
                found.append(name)
    ramps = " ".join(re.findall(r"\bramps?\s+(\w(?:\s*(?:,|and|&)\s*\w\b)*)\b", text, re.IGNORECASE)).upper()
    for road in ROADS:
        short = road.split()[-1] if road.startswith("Ramp") else None
        if (short and re.search(rf"\b{short}\b", ramps)) or re.search(rf"\b{road}\b", text, re.IGNORECASE) or (
                short and re.search(rf"\b(?:up|down|on|off|use|via) {short}\b", text)):
            found.append(road)
    return list(dict.fromkeys(found))


DOWN = r"\b(down|tagged out|tag on|broken down|parked up|out of service|breakdown|stopped)\b"
UP = r"\b(back in service|back in the run|released|tag off|running again|back up|good to go)\b"
CLOSED = r"\b(closed|shut|blocked)\b"
OPEN = r"\b(open|opened|reopened|open again|clear again)\b"
# Words that can turn a sentence round. The fixed rules do not guess at them.
UNSURE = (
    r"\b(not down|not closed|not open|no longer|isn't|aren't|might|may|maybe|if|unless|except|should be|almost|nearly|soon|"
    r"but|instead|while|whereas|only|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+n't)\b|\?"
)

# Words that make a release a plan, a condition or a denial.
NOT_YET = r"\b(not|never|cannot|will|to be|can be|might|may|maybe|should|if|unless|until|when|once|before|but|only|soon|\w+n't)\b|\?"
# Trouble in a line that names nothing this desk knows, such as "all trucks stop".
TROUBLE = rf"{DOWN}|{CLOSED}|\b(stop|stops|failed|broken|broke|lightning|evacuate|stand down|standby|park up|parks up)\b"


def released(line: Line, asset: str, said: str) -> bool:
    """Whether the line says that something is back at work now. A time later than the line is still a promise."""
    ahead = any(later(t, line.at) for t in re.findall(r"\b\d{1,2}:\d{2}\b", line.text))
    return bool(re.search(OPEN if asset in ROADS else UP, said, re.IGNORECASE)) and not ahead and not re.search(NOT_YET, line.text, re.IGNORECASE)


def later(time: str, at: str) -> str | None:
    """The time as HH:MM if it exists and is later than the line. "Until 3:30" written at 13:42 gives no end."""
    hours, mins = (int(x) for x in time.split(":"))
    return clock(hours * 60 + mins) if hours < 24 and mins < 60 and hours * 60 + mins > minutes(at) else None


def read_by_rules(line: Line) -> list[Fact]:
    assets = mentioned(line.text)
    if len(assets) != 1 or re.search(UNSURE, line.text, re.IGNORECASE):
        return []
    asset = assets[0]
    pairs = ((CLOSED, "closed"), (OPEN, "open")) if asset in ROADS else ((UP, "up"), (DOWN, "down"))
    states = [state for pattern, state in pairs if re.search(pattern, line.text, re.IGNORECASE)]
    if len(states) != 1 or (states[0] in ("up", "open") and not released(line, asset, line.text)):
        return []
    until = None
    if states[0] in ("down", "closed"):
        at = re.search(r"\b(?:until|till|before|back at|back by)\s+(\d{1,2}:\d{2})\b", line.text, re.IGNORECASE)
        hours = re.search(r"\bfor (\d{1,2}) hours?\b", line.text, re.IGNORECASE)
        if at:
            until = later(at[1], line.at)
        elif hours:
            until = clock(minutes(line.at) + 60 * int(hours[1]))
    return [Fact(line.number, asset, states[0], until, line.text)]


def check(raw: object, lines: dict[int, Line]) -> tuple[Fact | None, str]:
    """A fact counts only when the log line itself carries it."""
    if not isinstance(raw, dict):
        return None, "The reply is not a list of facts."
    line, asset, state = raw.get("line"), raw.get("asset"), raw.get("state")
    until, quote = raw.get("until") or None, raw.get("quote")
    said = f"{str(asset)[:20]} {str(state)[:12]}"
    if not isinstance(line, int) or line not in lines:
        return None, f"{said}: there is no such log line."
    text = lines[line].text
    if not isinstance(asset, str) or (asset not in TRUCKS and asset not in SHOVELS and asset not in ROADS):
        return None, f"{said}: there is no such equipment or road."
    if asset not in mentioned(text):
        return None, f"{said}: line {line} does not mention it."
    allowed = ("closed", "open") if asset in ROADS else ("down", "up")
    if state not in allowed:
        return None, f"{said}: this state does not exist for it."
    if not isinstance(quote, str) or len(quote) < 4 or (quote not in text and quote not in mask(text)):
        return None, f"{said}: the quote is not in line {line}."
    if until is not None and (not isinstance(until, str) or not re.fullmatch(r"\d{1,2}:\d{2}", until) or until not in text):
        return None, f"{said}: the time is not in line {line}."
    # Putting something back to work is the dangerous direction, so the quote must name it and say so.
    if state in ("up", "open") and (asset not in mentioned(quote) or not released(lines[line], asset, quote)):
        return None, f"{said}: the quote does not say that it is back."
    return Fact(line, asset, state, until and later(until, lines[line].at), quote), ""


def mask(text: str) -> str:
    """Takes the crew's names out before a line leaves the site."""
    return re.sub(rf"\b({'|'.join(CREW)})\b", "crew member", text, flags=re.IGNORECASE)


def settle(facts: list[Fact], lines: dict[int, Line], answers: dict[int, str]) -> tuple[dict[str, Fact], list[dict]]:
    """The newest word on each asset, and the lines that name an asset without a fact, or trouble without a known name.

    Such a line is never dropped in silence: a person says whether it takes the asset out.
    """
    state: dict[str, Fact] = {}
    open_lines = []
    for line in lines.values():
        mine = [f for f in facts if f.line == line.number]
        for fact in mine:
            state[fact.asset] = fact
        named = mentioned(line.text)
        left = [a for a in named if a not in {f.asset for f in mine}]
        if not left and (named or not re.search(TROUBLE, line.text, re.IGNORECASE)):
            continue
        answer = answers.get(line.number)
        if answer is None or (answer == "out" and not left):
            open_lines.append({"line": line.number, "at": line.at, "text": line.text, "assets": left})
        elif answer == "out":
            for asset in left:
                state[asset] = Fact(line.number, asset, "closed" if asset in ROADS else "down", None, line.text)
    return state, open_lines

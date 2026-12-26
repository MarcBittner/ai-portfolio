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


def mentioned(text: str) -> list[str]:
    """Known equipment and roads a line talks about, however they are written."""
    found = []
    for kind, number in re.findall(r"\b(trucks?|t|shovel|s|loader|l)[\s-]?0?(\d{1,2})\b", text, re.IGNORECASE):
        letter = kind[0].upper()
        name = f"T{int(number):02d}" if letter == "T" else f"{letter}{int(number)}"
        if name in TRUCKS or name in SHOVELS:
            found.append(name)
    for road in ROADS:
        short = road.split()[-1] if road.startswith("Ramp") else None
        if re.search(rf"\b{road}\b", text, re.IGNORECASE) or (short and re.search(rf"\b(?:up|down|on|off|use|via) {short}\b", text)):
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


def read_by_rules(line: Line) -> list[Fact]:
    assets = mentioned(line.text)
    if len(assets) != 1 or re.search(UNSURE, line.text, re.IGNORECASE):
        return []
    asset = assets[0]
    pairs = ((CLOSED, "closed"), (OPEN, "open")) if asset in ROADS else ((UP, "up"), (DOWN, "down"))
    states = [state for pattern, state in pairs if re.search(pattern, line.text, re.IGNORECASE)]
    if len(states) != 1:
        return []
    until = None
    if states[0] in ("down", "closed"):
        at = re.search(r"\b(?:until|till|before|back at|back by)\s+(\d{1,2}:\d{2})\b", line.text, re.IGNORECASE)
        hours = re.search(r"\bfor (\d{1,2}) hours?\b", line.text, re.IGNORECASE)
        if at:
            until = clock(minutes(at[1]))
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
    if not isinstance(quote, str) or len(quote) < 4 or quote not in text:
        return None, f"{said}: the quote is not in line {line}."
    if until is not None and (not isinstance(until, str) or not re.fullmatch(r"\d{1,2}:\d{2}", until) or until not in text):
        return None, f"{said}: the time is not in line {line}."
    # Putting something back to work is the dangerous direction, so the quote must name it and say so.
    release = OPEN if asset in ROADS else UP
    if state in ("up", "open") and (asset not in mentioned(quote) or not re.search(release, quote, re.IGNORECASE)):
        return None, f"{said}: the quote does not say that it is back."
    return Fact(line, asset, state, until, quote), ""


def mask(text: str) -> str:
    """Takes the crew's names out before a line leaves the site."""
    return re.sub(rf"\b({'|'.join(CREW)})\b", "crew member", text)


def settle(facts: list[Fact], lines: dict[int, Line], answers: dict[int, str]) -> tuple[dict[str, Fact], list[dict]]:
    """The newest word on each asset, and the lines that name an asset without a fact.

    Such a line is never dropped in silence: a person says whether it takes the asset out.
    """
    state: dict[str, Fact] = {}
    open_lines = []
    for line in lines.values():
        mine = [f for f in facts if f.line == line.number]
        for fact in mine:
            state[fact.asset] = fact
        left = [a for a in mentioned(line.text) if a not in {f.asset for f in mine}]
        if not left:
            continue
        answer = answers.get(line.number)
        if answer is None:
            open_lines.append({"line": line.number, "at": line.at, "text": line.text, "assets": left})
        elif answer == "out":
            for asset in left:
                state[asset] = Fact(line.number, asset, "closed" if asset in ROADS else "down", None, line.text)
    return state, open_lines

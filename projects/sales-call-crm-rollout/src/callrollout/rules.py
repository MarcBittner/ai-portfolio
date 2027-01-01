"""Plain rules that read a call. Each returns a value and the words it came from, or ("", "") when it finds nothing."""
import re
from datetime import date, timedelta

PROVIDERS = ["RoadTally", "FleetBeam", "TruckLedger", "HaulSight"]
NEEDS = {
    "safety": r"crash\w*|accidents?|cameras?|coaching|collisions?|video",
    "compliance": r"logs?|audits?|auditor|inspections?|hours of service|fined",
    "fuel": r"fuel|diesel|idling|idle",
    "maintenance": r"maintenance|breakdowns?|repairs?|oil changes?|fault codes?|mechanics?",
}
FIELDS = {"fleet_size": "Fleet size", "current_provider": "Current provider", "contract_end": "Contract ends",
          "next_meeting": "Next meeting", "decision_maker": "Who signs", "main_need": "Main need"}
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
          "december"]
VEHICLES = r"trucks|vehicles|vans|units|tractors|rigs|buses|pickups"
NOTHING = ("", "")


def lines(text: str, speaker: str = "") -> list[str]:
    out = []
    for raw in text.splitlines():
        who, sep, said = raw.strip().partition(":")
        if not sep:
            who, said = "", raw.strip()
        if said.strip() and (not speaker or not who or who.strip().lower() == speaker):
            out.append(said.strip())
    return out


def only(found: list[tuple[str, str]]) -> tuple[str, str]:
    """A rule answers only when everything it found agrees."""
    return found[0] if len({v for v, _ in found}) == 1 else NOTHING


def fleet_size(text: str, day: date) -> tuple[str, str]:
    found = []
    for said in lines(text, "buyer"):
        for m in re.finditer(rf"(?<![\d,.])(\d{{1,3}}(?:,\d{{3}})+|\d+) (?:{VEHICLES})\b", said, re.IGNORECASE):
            found.append((m[1].replace(",", ""), said))
    return only(found)


def current_provider(text: str, day: date) -> tuple[str, str]:
    return only([(p, said) for said in lines(text, "buyer") for p in PROVIDERS
                 if re.search(rf"\b{p}\b", said, re.IGNORECASE)])


def contract_end(text: str, day: date) -> tuple[str, str]:
    found = []
    for said in lines(text, "buyer"):
        if not re.search(r"\b(ends?|expires?|renews?)\b", said, re.IGNORECASE):
            continue
        for m in re.finditer(rf"\b({'|'.join(MONTHS)})\b(?: (\d{{4}}))?", said, re.IGNORECASE):
            month = MONTHS.index(m[1].lower()) + 1
            year = int(m[2]) if m[2] else day.year + (month < day.month)
            found.append((f"{year}-{month:02}", said))
    return only(found)


def next_meeting(text: str, day: date) -> tuple[str, str]:
    found = []
    for said in lines(text):
        if re.search(r"\b(ends?|expires?|renews?)\b", said, re.IGNORECASE):
            continue
        for m in re.finditer(rf"\b({'|'.join(MONTHS)}) (\d{{1,2}})\b(?! ?\d)", said, re.IGNORECASE):
            month = MONTHS.index(m[1].lower()) + 1
            try:
                when = date(day.year + (month < day.month), month, int(m[2]))
            except ValueError:
                continue
            if when > day:
                found.append((when.isoformat(), said))
    return only(found)


def decision_maker(text: str, day: date) -> tuple[str, str]:
    name = r"([A-Z][a-z]+ [A-Z][a-z]+)"
    verbs = r"(?:signs|approves|decides)\b"
    return only([(m[1], said) for said in lines(text, "buyer")
                 for m in re.finditer(rf"\b{name},?(?: [\w ]+,)? {verbs}", said)])


def main_need(text: str, day: date) -> tuple[str, str]:
    hits: dict[str, list[str]] = {}
    for said in lines(text, "buyer"):
        for need, words in NEEDS.items():
            found = re.findall(rf"\b(?:{words})\b", said, re.IGNORECASE)
            hits.setdefault(need, []).extend([said] * len(found))
    top = sorted(hits, key=lambda k: -len(hits[k])) if hits else []
    if not top or not hits[top[0]] or len(hits[top[0]]) == len(hits[top[1]]):
        return NOTHING
    return top[0], hits[top[0]][0]


RULES = {"fleet_size": fleet_size, "current_provider": current_provider, "contract_end": contract_end,
         "next_meeting": next_meeting, "decision_maker": decision_maker, "main_need": main_need}


def read(text: str, day: date) -> dict[str, tuple[str, str]]:
    return {f: rule(text, day) for f, rule in RULES.items()}


def within(day: date, value: str) -> bool:
    """A next meeting lies after the call and inside a year."""
    return day < date.fromisoformat(value) <= day + timedelta(366)

"""Turns a note from a customer call into a promise. Rules read it alone, or check what a model read."""
import re
from datetime import date, timedelta

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
          "december"]
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
NUMBERS = {w: i for i, w in enumerate(["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"], 1)}
# "may" and "march" are also verbs, so these two count only with a capital.
MONTH = (r"((?i:jan(?:uary)?|feb(?:ruary)?|apr(?:il)?|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?"
         r"|dec(?:ember)?)|Mar(?:ch)?|May)\b\.?")
DATE = re.compile(
    rf"(?P<iso>\b\d{{4}}-\d\d-\d\d\b)|(?P<dm>\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{MONTH}(?:,?\s+(\d{{4}})\b)?)"
    rf"|(?P<md>\b{MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}})\b)?)"
    rf"|(?P<end>\b(?i:end of)\s+{MONTH})|(?P<weeks>\b(?i:in|within)\s+(\w+)\s+(?i:weeks?)\b)"
    rf"|(?P<day>\b(?i:by|on|next)\s+(?i:({'|'.join(WEEKDAYS)}))\b)"
    # Month first, as in dollars and "Jan 27". Only after "by", "on" or "before": "24/7" and "1/2" are not dates.
    r"|(?P<num>\b(?i:by|on|before)\s+(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?![\d/]))")
WORTH = re.compile(r"(?:\$\s?(\d[\d,]*(?:\.\d+)?)\s?(k|m|thousand|million)?\b|\b(\d[\d,]*(?:\.\d+)?)(k)\b)"
                   r"(\s*(?:a|per|/|each|every)\s*(?:month|mo)\b)?", re.IGNORECASE)
NOT = re.compile(r"\b(?:no|not(?! only)|never|without|nor|cannot|\w+n['’]t)\b", re.IGNORECASE)
# A negation stops where the sentence turns to something else.
TURN = re.compile(r"\b(?:but|they|we|he|she|only|signed|asked|has|have|wants?|needs?|instead)\b", re.IGNORECASE)
NOT_YET = re.compile(r"\b(?:not|never|once|when|if|until|before|after|will|to be|to get|gets?|being|almost|nearly|\w+n['’]t)\b[^,.;\n]{0,25}$",
                     re.IGNORECASE)
# A signed paper that is not the contract.
OTHER_PAPER = re.compile(r"\s+(?:(?:the|an?|our|their)\s+)?(?:mutual\s+)?(?:nda|non-disclosure|loi|letter of intent)\b", re.IGNORECASE)
NAME = re.compile(r"\b(?:with|from|to|at|for|promised|told)\s+((?:[A-Z][\w&'’-]+)(?:\s+(?:[A-Z][\w&'’-]+|&)){0,3})")
SUBJECT = re.compile(r"(?:^|[.!?]\s+)((?:[A-Z][\w&'’-]+)(?:\s+[A-Z][\w&'’-]+){0,3})\s+(?:signed|wants?|needs?|asked|will)\b", re.MULTILINE)
NO_NAME = {*MONTHS, *(m[:3] for m in MONTHS), *WEEKDAYS, "i", "they", "we", "he", "she", "it", "sso", "the"}


def _month(text: str) -> int:
    return next(i for i, m in enumerate(MONTHS, 1) if m.startswith(text.lower().rstrip(".")[:3]))


def _day(year: str | None, month: int, day: int, start: date) -> date | None:
    try:
        found = date(int(year) if year else start.year, month, day)
        return found if year or found >= start else date(start.year + 1, month, day)
    except ValueError:
        return None


def _date_of(m: re.Match, start: date) -> date | None:
    g = m.groups()
    if m["iso"]:
        try:
            return date.fromisoformat(m["iso"])
        except ValueError:
            return None
    if m["dm"]:
        return _day(g[4], _month(g[3]), int(g[2]), start)
    if m["md"]:
        return _day(g[8], _month(g[6]), int(g[7]), start)
    if m["end"]:
        month = _month(g[10])
        first = _day(None, month, 1, start.replace(day=1))
        return first and (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    if m["weeks"]:
        n = NUMBERS.get(g[12].lower()) or (int(g[12]) if g[12].isdigit() and int(g[12]) <= 60 else None)
        return start + timedelta(weeks=n) if n else None
    if m["num"]:
        return _day(g[18], int(g[16]), int(g[17]), start)
    ahead = (WEEKDAYS.index(g[14].lower()) - start.weekday()) % 7
    return start + timedelta(days=ahead or 7)


def find_date(text: str, start: date) -> dict | None:
    found = [(m, d) for m in DATE.finditer(text) if (d := _date_of(m, start))]
    if not found:
        return None

    def rank(item: tuple[re.Match, date]) -> int:
        before = re.split(r"[.!?\n]", text[:item[0].start()])[-1]
        word = item[0][0].lower()
        return 0 if re.search(r"\b(?:by|before)\s*(?:the\s*)?$", before, re.IGNORECASE) or word.startswith("by ") else (
            1 if re.search(r"\b(?:live|deliver|ready|start)", before, re.IGNORECASE) else 2)
    m, d = min(found, key=rank)
    return {"value": d.isoformat(), "quote": m[0].rstrip(".")}


def find_worth(text: str) -> dict | None:
    m = WORTH.search(text)
    if not m:
        return None
    unit = (m[2] or m[4] or "").lower()
    amount = float((m[1] or m[3]).replace(",", "")) * {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6}.get(unit, 1)
    return {"value": round(amount * (12 if m[5] else 1)), "quote": m[0].strip()}


def find_signed(text: str) -> dict:
    quote = ""
    for m in re.finditer(r"\bsigned\b", text, re.IGNORECASE):
        if OTHER_PAPER.match(text, m.end()):
            continue
        before = NOT_YET.search(text[:m.start()])
        if not before:
            return {"value": True, "quote": m[0]}
        quote = quote or text[before.start():m.end()]
    return {"value": False, "quote": quote}


def find_customer(text: str, known: list[str]) -> dict | None:
    for name in known:
        m = re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.IGNORECASE)
        if m:
            return {"value": name, "quote": m[0]}
    for pattern in (NAME, SUBJECT):
        for m in pattern.finditer(text):
            if m[1].split()[0].lower() not in NO_NAME:
                return {"value": m[1], "quote": m[1]}
    return None


def refused_at(text: str, start: int, end: int) -> bool:
    """True when the words at this place are said not to be wanted."""
    before = re.split(r"[.!?;\n]", text[:start])[-1]
    for m in list(NOT.finditer(before))[-1:]:
        between = re.sub(r"^\s*(?:need|want|require|ask for|care about)\b", "", before[m.end():], flags=re.IGNORECASE)
        if not TURN.search(between):
            return True
    return bool(re.match(r"\s+(?:is|are|was|were)\s*(?:not\b|n['’]t\b)|\s+(?:isn|aren)['’]t\b", text[end:], re.IGNORECASE))


def _mentions(text: str, piece: dict) -> list[re.Match]:
    words = [w for w in [piece["name"], *piece["words"]] if w.strip()]
    pattern = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return list(re.finditer(rf"(?<!\w)(?:{pattern})s?(?!\w)", text, re.IGNORECASE)) if words else []


def find_needs(text: str, pieces: list[dict]) -> list[dict]:
    out = []
    for p in pieces:
        m = next((m for m in _mentions(text, p) if not refused_at(text, m.start(), m.end())), None)
        if m:
            out.append({"piece": p["id"], "quote": m[0]})
    return out


def by_rules(note: str, pieces: list[dict], start: date, customers: list[str]) -> dict:
    return {"customer": find_customer(note, customers), "date": find_date(note, start), "worth": find_worth(note),
            "signed": find_signed(note), "needs": find_needs(note, pieces), "maybe": [], "refused": []}


def _place(quote: object, note: str) -> re.Match | None:
    if not isinstance(quote, str) or not quote.strip():
        return None
    return re.search(r"\s+".join(re.escape(w) for w in quote.split()), note, re.IGNORECASE)


def _need_problem(need: object, note: str, pieces: list[dict]) -> str:
    if not isinstance(need, dict):
        return "an entry that is not a need"
    piece = next((p for p in pieces if p["id"] == need.get("piece")), None)
    if not piece:
        return f'"{str(need.get("piece"))[:40]}" is not a piece you can build'
    place = _place(need.get("quote"), note)
    if not place:
        return f'{piece["name"]}: the quoted words are not in the note'
    own = _mentions(place[0], piece)
    if not own and any(_mentions(place[0], p) for p in pieces):
        return f'{piece["name"]}: the quoted words are about something else'
    at = place.start() + own[0].start() if own else place.start()
    end = place.start() + own[0].end() if own else place.end()
    if refused_at(note, at, end) or (not own and NOT.search(place[0])):
        return f'{piece["name"]}: the note says they do not want it'
    return ""


def checked(said: dict, note: str, pieces: list[dict], start: date, customers: list[str]) -> dict:
    """Keeps only what the note proves. Where the model is refused or silent, the rules answer."""
    got = by_rules(note, pieces, start, customers)
    refused = []

    name = said.get("customer")
    if name:
        place = _place(name, note)
        if place:
            got["customer"] = {"value": next((c for c in customers if c.lower() == place[0].lower()), place[0]), "quote": place[0]}
        else:
            refused.append(f'Customer "{str(name)[:60]}" is not named in the note')

    for field, find in (("date", lambda t: find_date(t, start)), ("worth", find_worth)):
        value = said.get(field)
        if value in (None, "", 0):
            continue
        place = _place(said.get(f"{field}_quote"), note)
        proof = find(place[0]) if place else None
        if proof and proof["value"] == value:
            got[field] = {"value": value, "quote": place[0]}
        else:
            refused.append(f"{field.capitalize()} {str(value)[:40]} does not follow from the note")

    if isinstance(said.get("signed"), bool) and said["signed"] != got["signed"]["value"]:
        refused.append(f'Signed: the model says {"yes" if said["signed"] else "no"}, the note does not')

    listed, needs = said.get("needs"), []
    for need in listed[:30] if isinstance(listed, list) else []:
        problem = _need_problem(need, note, pieces)
        if problem:
            refused.append(problem[0].upper() + problem[1:])
        elif need["piece"] not in [n["piece"] for n in needs]:
            needs.append({"piece": need["piece"], "quote": _place(need["quote"], note)[0]})
    taken = {n["piece"] for n in needs}
    return {**got, "needs": needs, "maybe": [n for n in got["needs"] if n["piece"] not in taken], "refused": refused}

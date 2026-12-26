"""Finds the caller's own words for each fact.

A reading is a list of pointers: which fact, which line, which words. It never carries a value. `value_of` works the
value out from the quoted words, so a reader, plain rules or a model, can point at the wrong words but cannot supply a date.
"""
import re
from dataclasses import dataclass
from datetime import date

from .calls import RULES, Call
from .dates import Span, add_years, read_dates

FIELDS = {"when": "Date of the accident", "where": "State it happened in", "who": "Who was hurt",
          "age": "Age of the injured person", "owner": "Who owned the vehicle or property", "kind": "Kind of accident",
          "lawyer": "Lawyer on the case now", "fault": "Caller's share of the blame", "hurt": "Injury"}

CITIES = {
    "FL": "miami|tampa|orlando|jacksonville|fort lauderdale|pensacola|tallahassee|st\\.? petersburg|naples|sarasota",
    "GA": "atlanta|savannah|augusta|macon|decatur|athens|marietta",
    "NY": "new york city|brooklyn|queens|bronx|manhattan|staten island|buffalo|rochester|albany|syracuse|yonkers",
    "TX": "houston|dallas|austin|san antonio|fort worth|el paso|corpus christi|lubbock",
    "CA": "los angeles|san diego|san francisco|san jose|fresno|oakland|sacramento|bakersfield",
    "TN": "nashville|memphis|knoxville|chattanooga|murfreesboro",
}
OTHER_STATES = ("alabama|alaska|arizona|arkansas|colorado|connecticut|delaware|hawaii|idaho|illinois|indiana|iowa|kansas|"
                "kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|"
                "nevada|new hampshire|new jersey|new mexico|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|"
                "rhode island|south carolina|south dakota|utah|vermont|virginia|west virginia|wisconsin|wyoming")
CHILD = r"\b(?:son|daughter|child|kid|little (?:boy|girl)|grandson|granddaughter|nephew|niece|stepson|stepdaughter)\b"
ADULT = r"\b(?:mother|father|mom|dad|husband|wife|grandmother|grandfather|partner|roommate)\b"
VICTIM = (r"[^.?!]{0,40}\b(?:was hit|was hurt|was injured|was in|got|fell|broke|slipped|tripped|was struck|was riding|"
          r"when (?:he|she) fell)\b")
VEHICLE = (r"\b(?:crash\w*|wreck\w*|rear-ended|t-boned|collision|car|truck|pickup|van|suv|bus|motorcycle|crosswalk|"
           r"intersection|red light|backed into|hit by|ran over)\b")
FALL = r"\b(?:fell|fall|slipped|slip|tripped|trip|stairs|step|slide|sidewalk)\b"
OUTSIDE = {
    "a death": r"\b(?:passed away|died|killed|funeral|wrongful death)\b(?! me)",
    "medical care": r"\b(?:surgeon|malpractice|misdiagnos\w+|wrong dose|wrong medication|left something in|botched)\b",
    "a work injury": r"(?<!back )\b(?:at work|on the job|at my job|on a job site|on the job site)\b",
    "a care home": r"\b(?:nursing home|assisted living|care home)\b",
    "a product": r"\b(?:defective|recalled|recall|exploded)\b",
    "a dog bite": r"\b(?:dog bite|dog bit|bitten by|bit me)\b",
    "an assault": r"\b(?:assaulted|stabbed|punched|mugged|shot me|was shot)\b",
}
PUBLIC_THING = (r"(?:[\w-]+ ){0,2}(?:bus|truck|van|vehicle|car|sidewalk|park|pool|library|building|worker|employee|plow|"
                r"crew|property|hall|garage|playground|ambulance)")
PUBLIC = {
    "city": rf"\b(?:city|municipal|town|village) {PUBLIC_THING}|\b(?:police car|police cruiser|fire truck|public sidewalk|"
            r"public library|subway|owned by the city|city-owned|sanitation truck)\b",
    "county": rf"\bcounty {PUBLIC_THING}|\b(?:sheriff's|owned by the county)\b",
    "school": r"\b(?:school bus|public school|school district)\b",
    "state": rf"\bstate {PUBLIC_THING}|\b(?:state trooper|state park|owned by the state|state-owned)\b",
    "federal": r"\b(?:post office|postal|mail truck|usps|federal|military|army|navy|va hospital)\b",
}
LAW = r"(?:lawyer|attorney|law firm|firm)"
LAWYER_LEFT = (rf"\b(?:{LAW}|case|file)\b[^.?!]{{0,30}}\b(?:dropped|closed|quit|withdrew|let me go|stopped|retired)\b|"
               rf"\b(?:dropped|closed|quit|fired|withdrew)\b[^.?!]{{0,30}}\b(?:{LAW}|case|file)\b|"
               rf"\b(?:had|used to have) an? (?:{LAW})\b|\b(?:former|old|previous|last) {LAW}\b")
LAWYER_NONE = (rf"\b(?:no|without an?|don't have an?|do not have an?|haven't (?:got|hired|called|talked to) an?|never had an?|"
               rf"never (?:called|hired|talked to) an?) {LAW}\b|\bnever called anybody\b")
LAWYER_NOW = (rf"\b(?:i|we|i've|we've) (?:already |now |do |just )?(?:have|have got|got|hired|retained) (?:already )?an? {LAW}\b|"
              rf"\b(?:i|we) (?:already |just )?signed with\b|\bmy {LAW} (?:is|says|said|has|filed)\b")
# "I need a lawyer", "do I have to have a lawyer", "if I had a lawyer": a wish, not a lawyer on the case.
LAWYER_WISH = r"\b(?:should|need|want|wish|if|could|would|looking for|do i)\b"
WHOLE = (r"\b(?:completely|entirely|totally|all|100 percent|100%|just|simply) my (?:own )?fault\b|"
         r"\b(?:it was|was) my (?:own )?fault\b")
# Somebody else's opinion of the blame is not the caller's own account.
OPINION = r"\b(?:said|says|say|saying|told|tells|claims|claimed|thinks|blames|blamed|according to|report)\b"
# A lawyer, a fault or "not hurt" ends a case at once. Only a plain statement does that. Any doubt in the line keeps it open.
LAWYER_PLAIN = (
    r"^(?:(?:yes|yeah|yep|well),? )?(?:(?:i|we)(?: already| now| do| just)* (?:have|have got|got|hired|retained)|"
    rf"(?:i|we)'ve(?: already)?(?: got| hired| retained)?)(?: already)? an? {LAW}"
    r"(?: already| now| on (?:this|it|the case))*(?=[.,;!]|$)|"
    r"^(?:yes,? )?(?:i|we) (?:already |just )?signed with (?:a|another) (?:law )?firm\b|"
    rf"^(?:yes,? )?my {LAW} (?:is (?:handling|working on)|has filed|filed) (?:it|this|the case|suit)\b|"
    r"^(?:yes|yeah|yep|i do)[.!]?$")
LAWYER_DOUBT = (r"\b(?:but|can't|cannot|won't|wouldn't|couldn't|didn't|doesn't|not|never|stopped|gone|quit|dropped|closed|"
                r"ago|used to|for my|family|divorce|will|wills)\b")
FAULT_PLAIN = (r"^(?:(?:yes|yeah|no|honestly|well),? )?(?:it|the (?:crash|wreck|accident|fall)) was "
               r"(?:(?:completely|entirely|totally|all|100 percent|100%|just|simply) )?my (?:own )?fault(?=[.,;!]|$)")
FAULT_DOUBT = (r"\b(?:not|don't|didn't|never|thought|think|guess|maybe|insists?|waited|waiting|calling|call|sooner|earlier|"
               r"late|but)\b")
UNHURT_DOUBT = (r"\b(?:badly|seriously|much|now|anymore|at first|then|yet|that day|right away|other|driver|to speak of|but|"
                r"except|think|guess|maybe)\b")
PART = r"\b(?:partly|partially|half|somewhat|partial|a little) (?:my|at) (?:own )?fault\b|\bshared (?:the )?(?:blame|fault)\b"
SHARE = r"\b(?:i was|i'm|i am|me at|me|i were)\s+(?:about\s+|only\s+)?(?P<n>\d{1,3})\s*(?:percent|%)"
NOT_MINE = r"\b(?:not|wasn't|isn't) (?:really |all )?my fault\b"
UNHURT = (r"\b(?:nobody|no one|no-one|none of us) (?:was|got|is|were) (?:hurt|injured)\b(?! but| except)|\bno injur(?:y|ies)\b|"
          r"\b(?:i )?(?:wasn't|was not|am not|i'm not|not) (?:hurt|injured)\b|\bi'm (?:fine|okay|ok)\b(?! with| to)|"
          r"\bi feel fine\b")
HURT = (r"\b(?:broke|broken|fractur\w+|whiplash|surger(?:y|ies)|hurt|hurts|hurting|pain|painful|headaches?|stiff|sprain\w*|"
        r"concussion|bruis\w+|torn|tore|stitches|swollen|sore|cracked|fused|twisted|herniated|numb|burn(?:s|ed)?|"
        r"injur(?:y|ed|ies)|plates|killing me|dislocated|bleeding|lost a)\b")
WORD_AGE = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen".split())}
AGE_N = r"(\d{1,2}|" + "|".join(WORD_AGE) + ")"
AGE_THEN = (rf"\b(?:he|she|i|they)(?: was| were) (?:only |just |about )?{AGE_N}\b"
            r"(?=\s*(?:years? old|at the time|then|when|and|\.|,|;|$))")
AGE_NOW = (rf"\b(?:he's|she's|i'm|he is|she is|i am) (?:only |just |now )?{AGE_N}\b(?=\s*(?:years? old|now|\.|,|;|$))|"
           rf"\b{AGE_N}[- ]years?[- ]old (?:son|daughter|child|boy|girl|grandson|granddaughter|nephew|niece)")
INCIDENT = (r"\b(?:crash\w*|wreck\w*|accident|happened|fell|fall|slipped|tripped|hit|rear-ended|t-boned|collision|collapsed|"
            r"struck|backed into|scraped|dented|bus|it was)\b")
ASIDE = (r"\b(?:surgery|doctor|clinic|hospital|letter|born|birthday|lawyer|attorney|firm|dropped|closed|settled|scan|"
         r"stitches|passed away|died|therapy|insurance)\b")
WHEN_ASKED = r"(?i)\bwhen\b|\bwhat (?:was the )?(?:date|day)\b|\bhow long ago\b"


@dataclass(frozen=True)
class Found:
    field: str
    line: int
    quote: str
    value: list
    by: str = "rules"


def _agent_before(call: Call, n: int) -> str:
    return next((x.text for x in reversed(call.lines[:n - 1]) if x.agent), "") if n > 1 and call.lines[n - 2].agent else ""


def _hit(rx: str, text: str):
    return re.search(rx, text, re.I)


def _states(text: str) -> list[str]:
    out = [c for c, r in RULES.items() if re.search(rf"\b(?:{r['name']})\b", text, re.I)
           or re.search(rf"\b(?:{CITIES[c]})\b", text, re.I)]
    named = [c for c, r in RULES.items() if re.search(rf"\b{r['name']}\b", text, re.I)]
    if _hit(rf"\b(?:{OTHER_STATES})\b", text):
        # "Augusta, Maine" names a state outside the table; the city list must not overrule it.
        return named + ["other"]
    return named or out


def _sentence_with(text: str, quote: str) -> str:
    """The full sentences around a quote, so that "it was my fault" is never cut out of "I would not say it was my fault"."""
    at = text.lower().find(quote.lower())
    if at < 0:
        return quote
    first = max((m.end() for m in re.finditer(r"[.?!]\s+", text[:at])), default=0)
    last = re.search(r"[.?!](?:\s|$)", text[max(at, at + len(quote) - 1):])
    return text[first:max(at, at + len(quote) - 1) + last.start() + 1 if last else len(text)]


def value_of(field: str, quote: str, call: Call, line: int) -> list:
    """The values the quoted words support, or an empty list when they do not say it."""
    asked = _agent_before(call, line)
    said = call.lines[line - 1].text
    if field in ("lawyer", "fault", "hurt"):
        quote = _sentence_with(said, quote)
    yes, no = _hit(r"^(?:yes|yeah|yep|i do)\b", quote), _hit(r"^(?:no|nope)\b", quote)
    if field == "when":
        return read_dates(quote, call.called)
    if field == "where":
        return _states(quote)
    if field == "who":
        out = []
        if _hit(CHILD, quote) and not _hit(r"\bborn\b", quote):
            out.append("child")
        if _hit(ADULT, quote):
            out.append("adult")
        if _hit(r"\bi (?:was|got|broke|hurt|fell|slipped|tripped|had|twisted)\b|\bmy (?:own )?(?:neck|back|arm|leg|knee|hip|"
                r"wrist|ankle|shoulder|ribs?|elbow|foot|hand|head)\b|\bhit me\b", quote):
            out.append("self")
        return out
    if field == "age":
        out = []
        for tense, rx in (("then", AGE_THEN), ("now", AGE_NOW)):
            for m in re.finditer(rx, quote, re.I):
                n = next(v for v in m.groups() if v).lower()
                out.append((tense, int(n) if n.isdigit() else WORD_AGE[n]))
        return out
    if field == "owner":
        return [level for level, rx in PUBLIC.items() if _hit(rx, quote)]
    if field == "kind":
        out = [name for name, rx in OUTSIDE.items() if _hit(rx, quote)]
        return out or [k for k, rx in (("vehicle", VEHICLE), ("fall", FALL)) if _hit(rx, quote)][:1]
    if field == "lawyer":
        about = _hit(rf"\b{LAW}\b|working with|helping you", asked)
        out = []
        if _hit(LAWYER_LEFT, quote):
            out.append("left")
        if _hit(LAWYER_NONE, quote) or (no and about):
            out.append("none")
        now = _hit(LAWYER_NOW, quote) and not _hit(LAWYER_NONE, quote) and not _hit(LAWYER_WISH, quote)
        if now or (yes and about and not out):
            out.append("now")
            if "left" not in out and (_hit(LAWYER_DOUBT, said) or not _hit(LAWYER_PLAIN, quote)):
                out.append("left")
        return out
    if field == "fault":
        share = _hit(SHARE, quote)
        if share and _hit(r"fault|blame|responsible|liable", quote):
            return [min(int(share["n"]), 100)]
        if _hit(NOT_MINE, quote):
            return [0]
        if _hit(PART, quote):
            return ["part"]
        if not _hit(WHOLE, quote):
            return []
        plain = _hit(FAULT_PLAIN, quote) and not _hit(FAULT_DOUBT, quote) and not _hit(OPINION, said)
        return [100] if plain else [100, 0]
    if field == "hurt":
        rest = re.sub(UNHURT, " ", quote, flags=re.I)
        none = rest != quote
        return (["none"] if none else []) + (["hurt"] if _hit(HURT, rest) or (none and _hit(UNHURT_DOUBT, quote)) else [])
    return []


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]


def read_with_rules(call: Call) -> list[Found]:
    out = []
    for ln in call.lines:
        if ln.agent:
            continue
        asked = _agent_before(call, ln.n)
        for i, s in enumerate(_sentences(ln.text)):
            for field in FIELDS:
                if field == "when":
                    answers_when = i == 0 and re.search(WHEN_ASKED, asked)
                    if not (answers_when or _hit(INCIDENT, s)) or (_hit(ASIDE, s) and not _hit(INCIDENT, s)):
                        continue
                if field == "where" and _hit(r"\bi live in\b|\bi'm from\b|\bcalling from\b", s) and not _hit(INCIDENT, s):
                    continue
                if field == "who" and _hit(rf"{CHILD}|{ADULT}", s) and not (
                        _hit(f"(?:{CHILD}|{ADULT}){VICTIM}", s) or _hit(r"\bwho was (?:hurt|injured|in)\b", asked)):
                    continue
                value = value_of(field, s, call, ln.n)
                if field == "where" and len(value) > 1:
                    # "I live in Pensacola, but the crash was in Chattanooga": keep the clause that tells of the accident.
                    told = [v for c in re.split(r",? but |;", s) if _hit(INCIDENT, c) for v in _states(c)]
                    value = told or value
                if value:
                    out.append(Found(field, ln.n, s, value))
    return out


def _flat(s: str) -> str:
    return " ".join(s.replace("’", "'").split()).lower()


def check_reading(call: Call, reading, by: str = "model") -> tuple[list[Found], list[dict]]:
    """Keeps a pointer only when the caller said those words on that line and the words say what is claimed."""
    kept, out = [], []
    masked = masked_lines(call)
    for p in (reading if isinstance(reading, list) else [])[:60]:
        if not isinstance(p, dict):
            out.append({"field": "", "quote": "", "why": "Not a pointer to a line."})
            continue
        field, n, quote = p.get("field"), p.get("line"), p.get("quote")
        shown = {"field": FIELDS.get(field, "Unknown fact") if isinstance(field, str) else "Unknown fact",
                 "quote": quote[:200] if isinstance(quote, str) else ""}
        if shown["field"] == "Unknown fact":
            out.append(shown | {"why": "This check does not use that fact."})
            continue
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(call.lines) \
                or not isinstance(quote, str) or not quote.strip():
            out.append(shown | {"why": "It names no line of this call, or no words."})
            continue
        ln = call.lines[n - 1]
        if _flat(quote) not in _flat(ln.text) and _flat(quote) not in _flat(masked[n - 1]):
            out.append(shown | {"why": f"Line {n} does not contain these words."})
        elif ln.agent:
            out.append(shown | {"why": f"Line {n} is intake speaking, not the caller."})
        elif not (value := value_of(field, quote, call, n)):
            out.append(shown | {"why": f"The caller said this, but it does not say: {FIELDS[field].lower()}."})
        else:
            kept.append(Found(field, n, quote, value, by))
    return kept, out


def fill_gaps(call: Call, kept: list[Found]) -> list[Found]:
    """What the model left out, or had refused, is read by the plain rules."""
    have = {f.field for f in kept}
    return kept + [f for f in read_with_rules(call) if f.field not in have]


def masked_lines(call: Call) -> list[str]:
    names = [re.escape(w) for w in re.split(r"[\s-]+", call.caller) if len(w) > 1]
    out = []
    for ln in call.lines:
        t = re.sub(r"[\w.+-]{1,64}@[\w.-]{1,190}", "[email]", ln.text)
        t = re.sub(r"\b\d{3}-\d{2}-\d{4}\b", "[number]", t)
        t = re.sub(r"\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b", "[phone]", t)
        if names:
            t = re.sub(rf"\b(?:{'|'.join(names)})\b", "[name]", t, flags=re.I)
        out.append(t)
    return out


def birthday_18(tense: str, age: int, accident: date, called: date) -> tuple[date, date]:
    """First and last possible 18th birthday of somebody who was `age` on that day."""
    at = accident if tense == "then" else called
    first = add_years(at, 18 - age - 1)
    return date.fromordinal(first.toordinal() + 1), add_years(at, 18 - age)


__all__ = ["FIELDS", "Found", "Span", "birthday_18", "check_reading", "fill_gaps", "masked_lines", "read_with_rules", "value_of"]

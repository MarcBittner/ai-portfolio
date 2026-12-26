"""Reads one text from a homeowner. The rules here always run. A model may read more, but it cannot overrule the careful cases."""
import re

from pydantic import BaseModel

from .inputs import DAYS

URGENT = re.compile(
    r"smell\w*.{0,20}\bgas\b|\bgas\b.{0,12}(smell|leak|odou?r)|rotten egg|carbon monoxide|\bco (alarm|detector)|smoke|spark(s|ing)|burning"
    r"|on fire|flood|burst|sewage|water (is )?(coming|pouring|everywhere|all over)|full of water"
    r"|no heat(ing)?\b|no hot water", re.I)
STOP = re.compile(
    r"^\W*(stop|unsubscribe|quit|end|cancel|remove)\W*$|stop (all |these )?(text|messag|contact|send|call|bother)|^stop\b(?! by)"
    r"|unsubscribe|(don.?t|do not|never|quit) (text|messag|contact)|no more (text|messag|contact|call)|remove (me|my|us|this)\b"
    r"|(take|get) (me|us|my \w+|this \w+) off"
    r"|\bstop( please)?\W*$|\bopt(ing)? ?(me |us )?out|go away|leave (me|us) alone|wrong (number|person)", re.I)
PERSON = re.compile(
    r"price|\bcosts?\b|how much|\$|\bquote|cheaper|discount|refund|charged|invoice|\bbill\b|complain|manager|lawyer|attorney|warranty|insurance"
    r"|still (broken|leak|not|does|have|no)|last time|never (came|showed|called)|real person|human|robot|\bbot\b|talk to|speak|call me|leaking"
    r"|not working|broke|\bpay\b|payment|\bfees?\b|expensive|credit card|\bsue\b|lawsuit|scam", re.I)
NO = re.compile(r"^\W*(no|nope|nah)\b(?! (problem|worries))|not interested"
                r"|(don.?t|do not) (want|need)|rather not|no,? thank|not (now|right now|this week|today)|already (had|did|done|fixed|got|have)"
                r"|sold (the|my|our) house|we moved|maybe later|another time|changed my mind", re.I)
YES = re.compile(r"\b(yes|yeah|yep|yup|sure|ok|okay|please|works?|book|schedule|sounds good"
                 r"|that.?s (fine|good|great)|let.?s|come (by|out|over)|what times?|when can|go ahead)\b", re.I)
ANY = re.compile(r"any ?time|any day|whenever|whichever|either|first (available|open)|earliest|soonest|as soon as", re.I)
AGREES = re.compile(r"(\W*\b(yes|yeah|yep|yup|sure|ok|okay|perfect|great|good|fine|please|thanks|thank you|that|that.?s|it|is|works?|for (me|us)"
                    r"|will do|book it|sounds good|go ahead))+[\s.!]*", re.I)
PICK = re.compile(r"\b(first|1st|second|2nd|third|3rd|last) (one|time|option|is|works|sounds)", re.I)
PLACE = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "last": -1}
DAY = r"(mon|tue|wed|thu|fri|sat|sun)(?:s|rs|ur|urs|nes|r)?(?:day)?s?\b"
NOT_DAY = re.compile(rf"\b(?:not|no|any\w*(?: ?(?:day|time))? but|except|can.?t(?: do| make)?|cannot(?: do| make)?|won.?t(?: do| make)?)(?: on)? {DAY}", re.I)
REFUSES = re.compile(r"\b(not|never|none|neither|cannot|can.?t|won.?t|don.?t|doesn.?t|isn.?t|unless|except)\b", re.I)
MORNING = re.compile(r"morning|before (noon|lunch)|\bearly\b|(?<!\bi )\bam\b", re.I)
AFTERNOON = re.compile(r"afternoon|after (noon|lunch|work)|\bpm\b|\blate\b", re.I)
HOUR = re.compile(r"(?<![\d$:/-])(1[0-2]|[1-9])(?::[0-5]\d)? ?(am|pm|a\.m|p\.m)?(?![\d:/%-])", re.I)
WINDOW = re.compile(r"(?<![\d$:/-])(1[0-2]|[1-9]) ?(?:-|to) ?(?:1[0-2]|[1-9])(?=\W*$|[.,!]| ?(?:am|pm|works?|is|please|on|and|would)\b)", re.I)
AT = re.compile(r"\b(at|around|about|after|by)\W+$", re.I)


class Reading(BaseModel):
    intent: str  # visit, no, stop, person, unclear
    urgent: bool = False
    day: str = ""
    not_days: list[str] = []
    part: str = ""  # morning or afternoon
    hour: int = 0
    any_time: bool = False
    agrees: bool = False  # a plain yes, without a time
    pick: int = 0  # which of the offered times: 1, 2, 3, or -1 for the last
    source: str = "rules"
    note: str = ""


def _hour(text: str) -> int:
    if span := WINDOW.search(text):  # "Wed 12-4", as the agent writes it
        return int(span[1]) + (12 if int(span[1]) < 7 else 0)
    for m in HOUR.finditer(text):
        if not m[2] and not AT.search(text[:m.start()]):
            continue
        h = int(m[1])
        if m[2]:
            return h % 12 + (12 if m[2].lower().startswith("p") else 0)
        return h + 12 if h < 7 else h
    return 0


def by_rules(text: str) -> Reading:
    not_days = [m[1].capitalize() for m in NOT_DAY.finditer(text)]
    days = [m[1].capitalize() for m in re.finditer(rf"\b{DAY}", NOT_DAY.sub(" ", text), re.I)]
    parts = [p for p, found in (("morning", MORNING), ("afternoon", AFTERNOON)) if found.search(text)]
    time = {"not_days": not_days, "hour": _hour(text), "any_time": bool(ANY.search(text)), "agrees": bool(AGREES.fullmatch(text)),
            "day": days[0] if len(set(days)) == 1 else "", "part": parts[0] if len(parts) == 1 else ""}
    picked = PICK.search(text)
    if picked and not time["any_time"] and not days and not parts and not time["hour"]:
        time["pick"] = PLACE[picked[1].lower()]
    if len(set(days)) > 1:
        time |= {"part": "", "hour": 0, "any_time": False}
    note = ""
    if REFUSES.search(NOT_DAY.sub(" ", text)):  # "not in the morning", "I can't make either": which time is meant is not sure
        time, note = {"not_days": not_days}, "The reply rules a time out, so the agent asks again."
    urgent = bool(URGENT.search(text))
    if STOP.search(text):
        return Reading(intent="stop", urgent=urgent, note="The homeowner asks for no more texts.")
    if urgent:
        return Reading(intent="person", urgent=True, note="These words always go to a person at once.")
    if PERSON.search(text):
        return Reading(intent="person", note="Money, a complaint or a fault is for a person.")
    says_no, says_yes = bool(NO.search(text)), bool(YES.search(text) or picked or days or not_days or ANY.search(text) or _hour(text) or parts)
    if says_no and (days or time.get("any_time")):
        return Reading(intent="person", note="This can be read as yes and as no.")
    if says_no:
        return Reading(intent="no")
    return Reading(intent="visit", note=note, **time) if says_yes else Reading(intent="unclear", note="The words are not clear.")


def settle(text: str, model: dict | None) -> Reading:
    """The final reading. model holds intent, day, part and quote, or is None when no model answered."""
    rule = by_rules(text)
    if model is None:
        return rule.model_copy(update={"intent": "person"}) if rule.intent == "unclear" else rule
    said = model.get("intent")
    if rule.intent in ("stop", "person"):
        note = rule.note + (f' The model read "{said}" and was overruled.' if said in ("visit", "no", "stop", "person") and said != rule.intent else "")
        return rule.model_copy(update={"note": note})
    if said in ("stop", "person"):
        return Reading(intent=said, source="model", note="The model chose this.")
    if said not in ("visit", "no"):
        return rule.model_copy(update={"intent": "person", "note": "The model gave no usable reading."})
    if rule.intent != "unclear" and said != rule.intent:
        return Reading(intent="person", source="model", note=f'The rules read "{rule.intent}", the model "{said}". A person decides.')
    if said == "no":
        return Reading(intent="no", source="model")
    out = rule.model_copy(update={"intent": "visit", "source": "model"})
    day, part, quote = (str(model.get(k) or "").strip() for k in ("day", "part", "quote"))
    day = day.capitalize()[:3]
    if not quote or quote.lower() not in text.lower():
        if day or part:
            out.note = "The model named a time that is not in the text, so it was not used."
        return out
    several = len(set(m[1].lower() for m in re.finditer(rf"\b{DAY}", text, re.I))) > 1
    if day in DAYS and day != rule.day:
        if rule.day or rule.not_days or several:
            return out.model_copy(update={"day": "", "part": "", "hour": 0, "any_time": False, "pick": 0,
                                          "note": "Rules and model read another day, so the agent asks again."})
        out.day, out.note = day, ""
    if part in ("morning", "afternoon") and not rule.part and not rule.hour and not several:
        out.part, out.note = part, ""
    return out

"""Reads a sales call and finds what the buyer said, turn by turn. Only the buyer's words are evidence."""
import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

REP_LABELS = {"rep", "bdr", "sdr", "me", "caller", "agent", "sales", "seller", "sales rep"}
BUYER_LABELS = {"buyer", "prospect", "lead", "customer", "client", "contact", "them"}
MAX_TURNS = 400


@dataclass(frozen=True)
class Turn:
    n: int
    who: str  # rep or buyer
    name: str
    text: str


@dataclass(frozen=True)
class Finding:
    kind: str
    turn: int
    quote: str
    value: date | int | str | None = None
    asked: str | None = None  # the rep's question, when the buyer only said yes to it
    by: str = "rules"


class NeedSpeaker(ValueError):
    def __init__(self, names: list[str]):
        super().__init__(f"Which speaker is your rep: {', '.join(names)}?")
        self.names = names


# ---------- turns

LINE = re.compile(r"^\s*(?:[\[(]?\d{1,2}:\d{2}(?::\d{2})?[\])]?\s*[-–]?\s*)?([A-Za-z][\w.'’ -]{0,39}?)\s*"
                  r"(?:[\[(]\d{1,2}:\d{2}(?::\d{2})?[\])])?\s*:\s*(.*)$")


def turns_of(text: str, rep: str = "") -> list[Turn]:
    lines = []
    for raw in text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').splitlines():
        m = LINE.match(raw)
        label = " ".join(m[1].split()) if m and len(m[1].split()) <= 3 else None
        if raw.strip():
            lines.append((label, m[2].strip() if label else raw.strip(), raw.strip()))
    labels = list(dict.fromkeys(label for label, _, _ in lines if label))
    reps = [x for x in labels if x.lower() == rep.strip().lower()] if rep.strip() else []
    reps = reps or [x for x in labels if x.lower() in REP_LABELS]
    buyers = [x for x in labels if x.lower() in BUYER_LABELS and x not in reps]
    others = [x for x in labels if x not in reps and x not in buyers]
    if reps and not buyers:
        buyers = others
    elif buyers and not reps and len(others) == 1:
        reps = others
    if not reps and len(labels) >= 2:
        raise NeedSpeaker(labels[:8])
    if not reps or not buyers:
        raise ValueError("I need to see who said what. Start each line with the speaker, "
                         "for example \"Rep: ...\" and \"Buyer: ...\".")
    turns: list[Turn] = []
    for label, said, raw in lines:
        if label in reps or label in buyers:
            if said:
                turns.append(Turn(len(turns) + 1, "rep" if label in reps else "buyer", label, said))
        elif turns:
            last = turns[-1]
            turns[-1] = Turn(last.n, last.who, last.name, f"{last.text} {raw}")
    if len(turns) > MAX_TURNS:
        raise ValueError(f"This call has {len(turns)} turns. The limit is {MAX_TURNS}.")
    if not any(t.who == "buyer" for t in turns):
        raise ValueError("The buyer says nothing in this call, so there is nothing to check.")
    return turns


# ---------- numbers and dates

ONES = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                "seventeen eighteen nineteen".split(), range(1, 20), strict=True))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10), strict=True))
WORD = r"(?:" + "|".join([*TENS, *sorted(ONES, key=len, reverse=True)]) + r"|hundred|thousand)"
NUM = r"(?:\d{1,3}(?:,\d{3})+|\d+|(?:a )?" + WORD + r"(?:[ -](?:and )?" + WORD + r")*|a couple of|a few|an?)"


def number(s: str) -> int:
    s = s.lower().strip()
    if re.match(r"\d", s):
        return int(s.replace(",", ""))
    if s in ("a couple of", "a few"):
        return 2 if "couple" in s else 3
    total = part = 0
    for w in re.findall(r"[a-z]+", s):
        if w == "hundred":
            part = max(part, 1) * 100
        elif w == "thousand":
            total, part = total + max(part, 1) * 1000, 0
        else:
            part += ONES.get(w, 0) + TENS.get(w, 0)
    return total + part or 1


MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS |= {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m and m != "May"} | {"sept": 9}
SEASONS = {"spring": 3, "summer": 6, "autumn": 9, "fall": 9, "winter": 12}
MONTH = r"(?P<month>" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b"
LEAD = r"\b(?:until|till|in|by|before|from|of|to|through|around|about|for|next|this|early|mid|late|starting|after)\s+"


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def month_end(y: int, m: int) -> date:
    return date(y, m, calendar.monthrange(y, m)[1])


def when(phrase: str, call: date) -> date | None:
    """The date a spoken phrase means, seen from the day of the call. None when it names no future date."""
    s = " ".join(phrase.lower().replace(",", "").split())
    s = re.sub(r"\b(last|since|past)\s+(the\s+)?\w+|\b\w+ (weeks?|months?|years?) ago\b", " ", s)
    end = r"\b(?:the )?end of (?:the |this )?"
    q = (call.month - 1) // 3
    if m := re.search(end + r"(?:q([1-4])|(next )?(quarter|year|month))\b(?: (20\d\d))?", s):
        if m[1]:
            y = int(m[4]) if m[4] else call.year + (int(m[1]) <= q)
            return month_end(y, int(m[1]) * 3)
        if m[3] == "month":
            d = add_months(call.replace(day=1), 1 if m[2] else 0)
            return month_end(d.year, d.month)
        if m[3] == "year":
            return date(call.year + bool(m[2]), 12, 31)
        d = add_months(date(call.year, q * 3 + 1, 1), 5 if m[2] else 2)
        return month_end(d.year, d.month)
    if m := re.search(r"\bq([1-4])\b(?: (?:of )?(20\d\d))?", s):
        y = int(m[2]) if m[2] else call.year + (int(m[1]) <= q)
        return max(date(y, int(m[1]) * 3 - 2, 1), call) if y == call.year else date(y, int(m[1]) * 3 - 2, 1)
    if m := re.search(r"\b(this|next) (quarter|month|year)\b", s):
        nxt = m[1] == "next"
        if m[2] == "year":
            return date(call.year + 1, 1, 1) if nxt else date(call.year, 12, 31)
        if m[2] == "month":
            return add_months(call.replace(day=1), 1) if nxt else month_end(call.year, call.month)
        start = add_months(date(call.year, q * 3 + 1, 1), 3 if nxt else 2)
        return start if nxt else month_end(start.year, start.month)
    day = r"(?:(?P<d1>\d{1,2})(?:st|nd|rd|th)?(?: of)? )?"
    year = r"(?: (?P<d2>\d{1,2})(?:st|nd|rd|th)?\b(?!\d))?(?: (?P<year>20\d\d))?"
    for m in re.finditer(r"(?P<end>" + end + r"(?:next )?)?\b" + day + MONTH + year, s):
        # "may" and "march" are also verbs, so they need a word like "in" before them, a day or a year.
        if m["month"] in ("may", "march") and not (m["end"] or m["d1"] or m["year"] or s.strip(" .!") == m["month"]
                                                   or re.search(LEAD + r"$", s[:m.start("month")])):
            continue
        mon = MONTHS[m["month"]]
        d = int(m["d1"] or m["d2"] or 1)
        y = int(m["year"]) if m["year"] else call.year + (mon < call.month)
        if m["end"]:
            return month_end(y, mon)
        d = date(y, mon, min(max(d, 1), calendar.monthrange(y, mon)[1]))
        return max(d, call) if (y, mon) == (call.year, call.month) else d
    if m := re.search(r"\b(?:in|by|before|until|for|this|next)(?: the)?(?: next)? (spring|summer|autumn|fall|winter)\b", s):
        mon = SEASONS[m[1]]
        return date(call.year + (mon < call.month), mon, 1)
    if m := re.search(rf"\b(?:in|within|for|another|next|have|got|signed|a|of)\s+(?:about |around |another |the |next )*"
                      rf"({NUM})[ -](?:more )?(day|week|month|year)s?\b", s):
        n = number(m[1])
        if n > 600:
            return None
        days = {"day": n, "week": 7 * n}.get(m[2])
        return call + timedelta(days=days) if days else add_months(call, n * (12 if m[2] == "year" else 1))
    return None


# ---------- the buyer's sentences

def rx(p: str) -> re.Pattern:
    return re.compile(p, re.I)


HEDGE = rx(r"\b(i guess|guess so|maybe|perhaps|probably|sort of|kind of|suppose|might|possibly|more or less|not sure|we'll see"
           r"|(?:have|need|got) to (?:see|check|think)|let me (?:check|see|think)|i'll (?:try|see|check|think)|no idea|hm+)\b")
YES = rx(r"^(?:oh|well|um|ah|ok|okay|and|,|\s)*(?:yes|yeah|yep|yup|correct|exactly|right|that's right|absolutely|definitely"
         r"|sure|of course|it is|i am|i do|we do|we are)\b")
NO = rx(r"^(?:oh|well|um|ah|\s|,)*(?:no\b(?! problem| worries)|nope|not )|\b(?:can't|cannot|won't|doesn't|don't|isn't|not)\b")

PAIN_WORDS = (r"(?:by hand|manual(?:ly)?|re-?typ\w+|re-?key\w*|typ(?:e|es|ing) (?:it|them|every|each|all|in)\w*"
              r"|copy(?:ing)?(?:-| and )past\w+"
              r"|hours? (?:a|per|every|each|on)\b|(?:full|whole|half a|half|two|three|four) days? (?:a|per|every|each) \w+"
              r"|takes? (?:us |me |them )?(?:forever|ages|too long|hours|days|all day|half|(?:\w+ ){1,2}(?:hours|days|weeks))"
              r"|eat(?:s|ing)? (?:up|into) (?:my|our|the|a)"
              r"|los(?:e|es|ing)|lost|wast(?:e|es|ed|ing)|cost(?:s|ing)? us|miss(?:ed|ing)? (?!you|your)"
              r"|wrong(?! number| person)|mistakes?|errors?|complain\w*|behind|backlog|overtime|short[- ]staffed"
              r"|can't (?:keep up|cope|find|see|tell)|struggl\w+|frustrat\w+|nightmare|headache|pain(?:ful)?|slow|chaos|a mess"
              r"|problems?|issues?|burn\w* out|drown\w*|(?:go(?:es)?|went|ships?|shipped|arrives?) (?:out )?late)\b")
PAIN = rx(r"\b" + PAIN_WORDS)
PAIN_NEGATED = rx(r"\b(?:no|not|never|don't|doesn't|didn't|isn't|aren't|hardly|barely|without|rarely)\b(?:\W+\w+){0,3}?\W+"
                  + PAIN_WORDS)
# Words from the pain list that are about the past, about others or about this call.
PAIN_NOT = rx(r"\b(?<!we're )(?<!are )used to\b|\b(?:fixed|solved) (?:that|it|this)\b|\bcompetitors?\b|\blosing you\b|\blose my number\b"
              r"|\bproblem is\b.*\b(?:meeting|call|time)\b")
PAIN_DENIED = rx(r"\bnot (?:really |much of )?(?:a|an) (?:big |real )?(?:problem|issue)\b|\bwork(?:s|ing)? (?:just |perfectly )?fine\b"
                 r"|\b(?:we're|we are|it's|that's) (?:fine|good|ok|okay|happy) (?:with|as|the way|how)\b|\bunder control\b"
                 r"|\bno complaints\b|\bno (?:real )?need\b|\bdon't (?:really )?need (?:this|that|it|anything|another|a tool)\b"
                 r"|\bhappy with (?:what|how|our)\b|\bnot something we (?:struggle|have trouble|worry)\b")

ROLE = (r"(?:(?:managing|finance|financial|operations|sales|commercial|technical|marketing|it|general|plant|office)"
        r" (?:director|manager)|director(?: of \w+)?|head of \w+|vp(?: of)?(?: \w+)?|ceo|coo|cfo|cto|cio|cmo|co-?founder|founder"
        r"|owner|president|boss|board|partner|controller|wife|husband|father|mother|brother|sister)")
OUR = r"(?:our|the|my|your|his|her)\s+"
DECIDES = (r"(?:signs?|decides?|approves?|makes? (?:the|that|those|these)|ha(?:s|ve) the (?:final|last)|(?:has|have|needs?) to"
           r"|would (?:need|have) to|must|holds?|owns?)")
SELF = rx(r"\bi (?:can |could |do |will |would |'ll )?(?:also |just )?(?:decide|sign|approve|make (?:the|that|those|these)"
          r" (?:final )?(?:calls?|decisions?)|(?:own|hold|have) (?:the|that) budget|have the (?:final|last) (?:say|word))\b"
          r"|\b(?:that's|it's|this is|it is|that is|that one is|is) (?:all |entirely )?my (?:own )?(?:decision|call|budget)\b"
          r"|\bup to me\b|\bdecision is mine\b|\bi'm the (?:one who|decision|owner)\b")
OTHER = [rx(rf"\b(?:decide|sign off|agree)\b[^.?!]{{0,25}}?\bwith (?:{OUR})?({ROLE})\b"),
         rx(rf"\b({ROLE})\b[^.?!]{{0,30}}?\b{DECIDES}\b"),
         rx(rf"\b(?:run|check|clear|take|pass|talk|speak|bring|agree)\b(?: (?:it|this|that|them))?(?: \w+)?"
            rf" (?:by|with|past|to|up with) (?:{OUR})?({ROLE})\b"),
         rx(rf"\b(?:joint|shared) decision\b.{{0,30}}?\b({ROLE})\b"),
         rx(rf"\b(?:approval|sign-?off|okay|ok|go-ahead|yes) from (?:{OUR})?({ROLE})\b"),
         rx(rf"\b(?:up to|down to|signed off by|approved by|decided by) (?:{OUR})?({ROLE})\b")]
ME_AND = rx(rf"\b(?:me|i|we|myself)\b,? (?:and|plus|(?:together )?with) (?:{OUR})?({ROLE})\b")
NOT_ME = rx(r"\bnot (?:entirely |only |really )?(?:my (?:call|decision|budget)|mine|up to me|the one who)\b"
            r"|\bi (?:don't|can't|cannot|do not) (?:decide|sign|approve|make (?:the|that|those))\b|\bsomeone else decides\b")
DECIDER_Q = rx(r"\b(?:who|sign(?:s|ed)? off|sign(?:s)? (?:it|this|that)|decides?|decision|approves?|budget holder|final say)\b")

JOIN = r"(?:join|joins|be there|be on|make it|come|comes|coming|attend|sit in|dial in|be in)"
JOINS = rx(rf"\b(?:{ROLE}|he|she|they|him|her|them)\b.{{0,25}}\b{JOIN}\b"
           rf"|\bi(?:'ll| will| can)(?: also)? (?:bring|invite|add|include|loop in|get) (?:(?:{OUR})?{ROLE}|him|her|them)\b")
WILL_ASK = rx(r"\b(?:i'll|i will|let me|i can|i could|i need to|i have to|i should) (?:ask|see|check|try)\b")
JOIN_Q = rx(rf"\b{JOIN}\b")

INTENT = rx(r"\b(?:want|need|have to|must|plan\w*|aim\w*|goal|hop(?:e|ing)|would like|we'd like|looking to|deadline|start|live"
            r"|in place|sorted|replace|switch|decide|before|by|ready)\b")
WHEN_Q = rx(r"\b(?:when|by when|timeline|time ?frame|how soon|what date|deadline|which month)\b")
MEET_Q = rx(r"\b(?:meet|talk|speak|free|call you|catch you|good time)\b")
ASAP = rx(r"\b(?:as soon as possible|asap|right away|straight away|immediately|yesterday)\b")

CONTRACT = rx(r"\b(?:signed|renewed|agreed)\b(?! off)[^.?!]{0,40}\b(?:contract|deal|agreement|licen[cs]e|subscription|years?|months)\b"
              r"|\brenewal (?:date )?(?:is|comes)\b"
              r"|\b(?:contract|agreement|licen[cs]e|subscription)\b[^.?!]{0,40}\b(?:runs?|ends?|until|till|through|expires?|renews?"
              r"|is up|'s up|up in|up for)\b|\b(?:locked|tied) in(?:to)?\b|\bunder contract\b|\bcommitted (?:to|until|with)\b")
CONTRACT_NOT = rx(r"\b(?:not|no|never|aren't|out of|without|customers?|clients?)\b")
CONTRACT_Q = rx(r"\b(?:it|that|this|contract|agreement|licen[cs]e|subscription|deal)\b[^?]{0,30}\b(?:end|ends|run out|runs out"
                r"|expire|expires|renew|renews|up)\b")
BUDGET = rx(r"\b(?:no|don't have (?:a|any|the)?|out of|zero|without)\s?(?:\w+ ){0,2}budget\b(?! (?:problem|issue|concern|limit))"
            r"|\bbudget(?:'s| is| has been) (?:all )?(?:gone|spent|frozen|used|closed)\b|\b(?:budget|spending) freeze\b")
BUDGET_Q = rx(r"\bbudget\b")

SIZE = rx(rf"\b(?:we're|we are|we have|we've got|there are|company of|we employ|down to|grown to|up to)\s+(?:now |currently |only )?"
          rf"(?:down to |up to |at )?(?:about |around |roughly |just |only |some |maybe )*({NUM})\s+(?:people|employees|staff|heads|of us)\b"
          r"(?!\s+(?:in (?!total|all|the company)|on|doing|who|that|typing|entering|at|just|working|for|to|here (?:in|on)))")

SIZE_Q = rx(r"\bhow (?:big|many)\b.*\b(?:company|in total|employees|are you)\b")

DAY = rx(r"\b(?:mon|tues?|wednes|thurs?|fri|satur|sun)day\b|\b(?:mon|tue|wed|thu|fri)\b|\btomorrow\b|\btoday\b"
         r"|\b\d{1,2}(?:st|nd|rd|th)\b|\b\d{1,2} (?:" + "|".join(MONTHS) + r")\b|\b(?:" + "|".join(MONTHS) + r") \d{1,2}\b")
CLOCK = rx(r"\bat (?:noon|half past \w+|\d{1,2}|" + "|".join(list(ONES)[:12]) + r")\b|\b\d{1,2}(?::\d\d)? ?(?:am|pm|a\.m|p\.m|o'clock)"
           r"|\b\d{1,2}:\d\d\b|\bnoon\b")
CANCEL = rx(r"\b(?:cancel|reschedule|postpone)\s*(?:$|[.,!]|(?:it|this)\b|(?:on |for )?(?:mon|tues|wednes|thurs|fri)day|(?:our|the) (?:meeting|call|demo)\b)")
ACCEPT = rx(r"(?<!n't )(?<!not )\b(?:works?|suits?)\b|\b(?:is|that's|sounds|looks) (?:fine|good|great|perfect)\b|\bsee you\b|\btalk (?:then|to you)\b"
            r"|\bbook it\b|\bput it in\b|\bsend (?:me |us |over )?(?:the|an|that|your)? ?(?:calendar )?invite\b|\blet's do\b"
            r"|\bi'll be there\b|\bfine by me\b|\bgood for me\b|\bcount me in\b|\bshould be (?:fine|ok|okay|good)\b|\bis better\b|\bdon't see why not\b|^(?:great|perfect|fine|deal)\b")
BRUSH = rx(r"\bsend (?:me |us |over |it )*(?:\w+ ){0,2}(?:something|info|information|e-?mail|deck|brochure|details|material|pdf)\b"
           r"|\bcall (?:me )?(?:back )?(?:later|some other|another)\b|\bnot a good time\b|\bno time\b")

OPT_OUT = rx(r"\b(?:don't|do not|never) (?:\w+ )?(?:call|contact|e-?mail|ring|phone)\b.{0,20}\b(?:again|any ?more|ever)\b"
             r"|\bstop (?:calling|e-?mailing|contacting|ringing)\b|\b(?:take|remove) (?:me|us|my number|our number) (?:off|from)\b"
             r"|\b(?:don't|do not) (?:ever )?(?:call|contact|ring|phone) (?:me|us)\s*[.!]?$|\b(?:lose|delete) my number\b"
             r"|\bunsubscribe\b|\bdo not contact\b")
CALL_ME = rx(r"\b(?:call|ring|try|contact|e-?mail|phone|come back to|get back to|speak to) (?:me|us)\b|\b(?:talk|speak) again\b")
NOT_INTERESTED = rx(r"\b(?:not (?:really |at all )?interested|no interest|not looking (?:at the moment|right now|for anything))\b(?!.*\bbut\b)")


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?;])\s+", text) if s.strip()]


def clear_yes(text: str) -> bool:
    return bool(YES.search(text)) and not HEDGE.search(text) and not NO.search(text)


def running_contract(s: str) -> bool:
    """A "no" counts only when it stands before the contract in the same part of the sentence."""
    m = CONTRACT.search(s)
    return bool(m) and not CONTRACT_NOT.search(s[:m.start()].split(",")[-1] + m[0])


def role_in(text: str) -> str | None:
    m = re.search(rf"\b({ROLE})\b", text, re.I)
    return tidy_role(m[1]) if m else None


def tidy_role(r: str) -> str:
    return r.upper() if re.fullmatch(r"(?i)c[a-z]o", r) else re.sub(r"(?i)\bvp\b", "VP", re.sub(r"(?i)\bit\b", "IT", r.lower()))


def read(turns: list[Turn], call: date) -> list[Finding]:
    out: list[Finding] = []
    prev = ""
    for t in turns:
        if t.who == "rep":
            prev = t.text if not prev or turns[t.n - 2].who != "rep" else f"{prev} {t.text}"
        else:
            out += _buyer_turn(t, prev, call)
            prev = ""
    return out


def _buyer_turn(t: Turn, prev: str, call: date) -> list[Finding]:
    out: list[Finding] = []
    yes = clear_yes(t.text)
    parts = sentences(t.text)
    says = [s for s in parts if not s.rstrip().endswith("?")]
    short = len(t.text.split()) <= 8

    def add(kind, quote, value=None, asked=None):
        out.append(Finding(kind, t.n, quote, value, asked))

    for s in says:
        if OPT_OUT.search(s):
            add("opt_out", s)
        elif CALL_ME.search(s) and not re.search(r"(?i)(?:don't|do not|never) (?:\w+ )?$", s[:CALL_ME.search(s).start()]) and (d := when(s, call)) and d > call:
            add("call_me", s, d)
        elif NOT_INTERESTED.search(s):
            add("not_interested", s)

    timed = bool(DAY.search(f"{prev} {t.text}") and CLOCK.search(f"{prev} {t.text}"))

    for i, s in enumerate(says):
        if running_contract(s):
            add("contract", s, when(s, call) or (when(says[i + 1], call) if i + 1 < len(says) else None))
        elif BUDGET.search(s):
            add("budget", s, when(s, call) or (when(says[i + 1], call) if i + 1 < len(says) else None))
    blocked = {f.quote for f in out}

    for s in says:
        if s in blocked:
            continue
        if PAIN_DENIED.search(s) and not (timed or when(s, call)):
            add("pain_denied", s)
        elif PAIN.search(s) and not PAIN_NEGATED.search(s) and not PAIN_NOT.search(s) and len(s.split()) >= 3:
            add("pain", s)
    if prev and PAIN.search(prev) and YES.search(t.text) and short and not any(f.kind == "pain" for f in out):
        add("pain_agreed", t.text, None, prev)

    out += _decider(t, prev, says, yes, short)

    if absent := next((s for s in says if NO.search(s) and JOINS.search(s)), None):
        add("decider_absent", absent)
    elif not NO.search(t.text) and not HEDGE.search(t.text) and not WILL_ASK.search(t.text):
        joined = next((s for s in says if JOINS.search(s)), None)
        if joined:
            add("decider_joins", joined)
        elif yes and JOIN_Q.search(prev) and "?" in prev:
            add("decider_joins", t.text, None, prev)

    asks_when = bool(WHEN_Q.search(prev) and "?" in prev and not MEET_Q.search(prev))
    if not any(f.kind in ("contract", "budget") for f in out):
        dated = next(((s, d) for s in says if not CLOCK.search(s) and not re.search(r"(?i)\bago\b", s)
                      and (d := when(s, call))), None)
        asap = next((s for s in says if ASAP.search(s)), None)
        if asks_when and dated and CONTRACT_Q.search(prev):
            add("contract", dated[0], dated[1])
        elif asks_when and dated and BUDGET_Q.search(prev):
            add("budget", dated[0], dated[1])
        elif dated and (asks_when or INTENT.search(dated[0])) and not PAIN.search(dated[0]):
            add("timing", *dated)
        elif asap:
            add("timing", asap, call)
        elif yes and "?" in prev and INTENT.search(prev) and not CLOCK.search(prev) and (d := when(prev, call)):
            add("timing", t.text, d, prev)

    for s in says:
        if m := SIZE.search(s) or (SIZE_Q.search(prev) and re.search(rf"\b((?!an?\b){NUM})\b", s, re.I)):
            add("size", s, number(m[1]))
            break

    if BRUSH.search(t.text) or any(CANCEL.search(s) for s in says):
        add("not_agreed", t.text)
    elif timed:
        accepted = ACCEPT.search(t.text) and (DAY.search(t.text) or "why not" in t.text.lower())
        if HEDGE.search(t.text) or (NO.search(t.text) and not accepted):
            if short or DAY.search(t.text):
                add("not_agreed", t.text)
        elif yes or ACCEPT.search(t.text):
            add("agreed", t.text, None, prev or None)
    return out


def _decider(t: Turn, prev: str, says: list[str], yes: bool, short: bool) -> list[Finding]:
    for s in says:
        for p in OTHER:
            if m := p.search(s):
                return [Finding("decider_other", t.n, s, tidy_role(m[1]))]
        if NOT_ME.search(s):
            return [Finding("decider_other", t.n, s, "someone else")]
    for s in says:
        if SELF.search(s) and not HEDGE.search(s):
            return [Finding("decider_self", t.n, s)]
    if not (prev and "?" in prev and DECIDER_Q.search(prev)) or HEDGE.search(t.text) or not short:
        return []
    if m := ME_AND.search(t.text):
        return [Finding("decider_other", t.n, t.text, tidy_role(m[1]), prev)]
    if re.search(r"(?i)^(?:that's |it's |that would be |that'd be |just |only )*(?:me|i do|i am|myself)\b", t.text):
        return [Finding("decider_self", t.n, t.text, None, prev)]
    if role := role_in(t.text):
        return [Finding("decider_other", t.n, t.text, role, prev)]
    you = re.search(r"(?i)\b(?:are|do|can|would) you\b|\byour (?:call|decision)\b", prev)
    if yes:
        return [Finding("decider_self", t.n, t.text, None, prev)] if you and not role_in(prev) else (
            [Finding("decider_other", t.n, t.text, role_in(prev), prev)] if role_in(prev) else [])
    if you and NO.search(t.text):
        return [Finding("decider_other", t.n, t.text, "someone else", prev)]
    return []

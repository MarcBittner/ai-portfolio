"""Reads what a court order changes, by fixed rules. A model's reading is held to the same sentences."""
import datetime as dt
import re
from dataclasses import dataclass, field

MONTHS = "january february march april may june july august september october november december".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_WD = r"(?:(?P<wd>mon|tues|wednes|thurs|fri|satur|sun)day,?\s+)?"
DATE = re.compile(
    _WD + r"(?:the\s+)?(?:"
    rf"(?P<m1>{_MONTH})\s+(?P<d1>\d{{1,2}})(?:st|nd|rd|th)?,?\s+(?P<y1>\d{{4}})"
    rf"|(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?(?P<m2>{_MONTH}),?\s+(?P<y2>\d{{4}})"
    r"|(?P<m3>\d{1,2})/(?P<d3>\d{1,2})/(?P<y3>\d{4})|(?P<y4>\d{4})-(?P<m4>\d{2})-(?P<d4>\d{2}))\b", re.I)

NUMBERS = {w: n for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen twenty".split())} | {
    "twenty-one": 21, "twenty-eight": 28, "thirty": 30, "forty-five": 45, "sixty": 60, "ninety": 90,
    "one hundred twenty": 120, "one hundred eighty": 180}
_NUM = r"(?:\b(?:one hundred (?:twenty|eighty)|[a-z]{3,10}(?:-[a-z]{3,5})?)\s{1,3}\((?P<paren>\d{1,3})\)|(?P<num>\d{1,3})|(?P<word>" + \
    "|".join(sorted(NUMBERS, key=len, reverse=True)) + r"))"
LENGTH = re.compile(_NUM + r"[\s-]+(?:calendar\s+)?(?P<unit>days?|weeks?|months?)\b", re.I)

# Order matters: the first pattern that covers a stretch of text wins it.
EVENTS: list[tuple[str, str, str]] = [
    ("objections", "Objections to pretrial disclosures", r"objections to (?:the )?(?:pre-?trial|rule 26\(a\)\(3\)) disclosures?"),
    ("rebuttal", "Rebuttal expert disclosures",
     r"rebuttal[\s-]+experts?(?:\s+(?:witness(?:es)?|disclosures?|reports?|designations?))*|expert rebuttal\w*(?: (?:reports?|disclosures?))?"),
    ("responses", "Responses to dispositive motions",
     r"(?:responses?|oppositions?) (?:to|in opposition to) (?:any |the |all )*(?:dispositive motions?|motions? for summary judgment)"),
    ("limine", "Motions in limine", r"motions? in limine"),
    ("expert_motions", "Motions to exclude experts", r"daubert motions?|motions? to exclude experts?(?: testimony)?"),
    ("expert", "Expert disclosures",
     r"(?:disclosure|designation) of experts?(?: witness(?:es)?)?|experts?(?: witness(?:es)?)? (?:disclosures?|designations?|reports?)"),
    ("final_pretrial", "Final pretrial conference", r"(?:final )?pre-?trial conference"),
    ("pretrial_disclosures", "Pretrial disclosures", r"pre-?trial disclosures?|rule 26\(a\)\(3\) disclosures?"),
    ("pretrial_order", "Joint pretrial order", r"(?:joint |proposed )*pre-?trial (?:order|statement|memorand\w+)"),
    ("trial_briefs", "Trial briefs", r"trial (?:briefs?|memorand\w+)"),
    ("jury_instructions", "Proposed jury instructions", r"(?:proposed )?jury instructions"),
    ("initial", "Initial disclosures", r"initial disclosures?"),
    ("written", "Last day to serve written discovery", r"(?:serve |serving )?written discovery(?: requests?)?|discovery requests"),
    ("dispositive", "Dispositive motions", r"dispositive motions?|motions? for summary judgment|summary[\s-]judgment motions?"),
    ("offer", "Offer of judgment", r"offers? of judgment"),
    ("amend", "Amended pleadings", r"(?:motions? to )?amend(?:ed|ing)?(?: the)? pleadings|amendment of pleadings|joinder of parties"),
    ("mediation", "Mediation", r"mediat(?:ion|e)|settlement conference"),
    ("status_report", "Joint status report", r"(?:joint )?status report"),
    ("status_conference", "Status conference", r"(?:status|case management|scheduling) conference"),
    ("hearing", "Hearing", r"(?<!pre-)(?:oral argument|hearing)"),
    ("expert_discovery", "Expert discovery closes", r"(?:(?:close|completion|end) of )?expert discovery"),
    ("discovery_close", "Discovery closes",
     r"(?:(?:close|completion|end) of )?(?:all |fact )*discovery(?! (?:responses?|disputes?|motions?|plan|conference|orders?|materials?))"),
    ("trial", "Trial", r"(?<!pre-)\b(?:jury |bench )?trial(?! (?:exhibits?|subpoenas?|witness))"),
]
NAMES = {k: n for k, n, _ in EVENTS}
SETTINGS = ("trial", "final_pretrial")
_EVENT_RX = [(k, re.compile(rf"\b(?:{p})\b", re.I)) for k, _, p in EVENTS]

# "Objections to expert disclosures" is not the expert deadline.
_ABOUT = re.compile(r"\b(?:respon\w+|oppos\w+|objections?|repl(?:y|ies)|motions?|challenges?|supplement\w*|related|relating)\s+"
                    r"(?:to|regarding|concerning|against|about)\s+(?:(?:the|any|all|such)\s+)*$", re.I)
_FILLER = re.compile(r"\b(?:deadline|due|date|last day|for|to|the|an?|file|serve|of|plaintiff'?s?'?|defendants?'?s?|filing|serving)\b|[\W_]", re.I)

_ALL = re.compile(r"\ball (?:of the )?(?:(?:other|remaining|unexpired|pending|existing|current|case|pre-?trial|court|scheduling[\s-]order|such)\s+)*"
                  r"(?:deadlines|dates|settings|hearings)\b|\bthe (?:remaining|other) (?:\w+ )?(?:deadlines|dates)\b", re.I)
_EXCEPT = re.compile(r"\b(?:except(?:ing)?(?: for)?|excluding|other than|with the exception of|but not)\b", re.I)
_KEEP = re.compile(r"\bremains?\b|\bunchanged\b|\bunaffected\b|\b(?:is|are|do|does|shall|will) not (?:be )?(?:chang|extend|affect|mov|modif|continu)\w*", re.I)
_DENIED = re.compile(r"\bdenie[ds]\b|\bdenies\b|\bdeclines?\b|\boverruled\b", re.I)
_ASKED = re.compile(r"\b(?:(?<!discovery )requests?(?!\s+(?:is|are)\b)|asks?|proposes?|proposed that|seeks?|moves? (?:for|to)|moved (?:for|the court)|would like)\b", re.I)
_OFF = re.compile(r"\b(?:vacated?s?|stricken|cancell?ed|removed from the calendar|stayed)\b", re.I)
_STAY = re.compile(r"\b(?:action|case|matter|proceedings?|litigation)\b[^.]{0,40}\bstayed\b", re.I)
_LONGER = re.compile(r"\b(?:extend|continu|enlarg|postpon|mov|push|adjourn|reset)\w*\b", re.I)
_OLD = re.compile(r"\b(?:currently|previously|originally|presently|formerly|now|held)\b[^,;.]{0,30}$|\b(?:from|instead of|rather than)\s+(?:the\s+)?$", re.I)
_TURN = re.compile(r"[,;]?\s+(?:and|but|while|except(?: that)?|provided(?: that)?|however),?\s+", re.I)
_HEAD = re.compile(r"^\W*(?:dated?|entered|signed|filed|so ordered)\b", re.I)
_JOIN = re.compile(r"^[\s,]*(?:and|or|,|&|the|all|any|deadlines?|for|to|serve|file|filing|of|plaintiff's|defendant's|[\s,])*$", re.I)
_THIS_ORDER = r"(?:(?:the )?(?:entry|date|issuance|service) of )?(?:this|the) (?:court's )?order"
_ABBREV = re.compile(r"(?:\b(?:no|nos|v|vs|a\.m|p\.m|jan|feb|mar|apr|aug|sept?|oct|nov|dec|fed|r|civ|p|inc|co|corp|dr|mrs?|ms|ecf|dkt|u\.s)|^\s*\d{1,2}|\b[A-Z])\.$", re.I)


MAX_DATES = 80


class TooMuch(ValueError):
    pass


@dataclass
class DateHit:
    start: int
    end: int
    date: dt.date | None
    weekday: int | None
    raw: str


@dataclass
class Op:
    action: str  # set, shift, vacate, count, keep, shift_all, vacate_all, keep_all, stay
    key: str = ""
    name: str = ""
    date: dt.date | None = None
    weekday: int | None = None
    days: int | None = None
    direction: str = ""
    anchor: str = ""
    excepted: list[str] = field(default_factory=list)
    settings: bool = False
    clause: str = ""
    start: int = 0
    end: int = 0
    by: str = "rules"


@dataclass
class Unread:
    start: int
    end: int
    date: dt.date | None
    clause: str
    reason: str


@dataclass
class Reading:
    ops: list[Op]
    unread: list[Unread]
    order_date: dt.date | None


def find_dates(text: str) -> list[DateHit]:
    out = []
    for m in DATE.finditer(text):
        g = m.groupdict()
        n = next(i for i in "1234" if g[f"y{i}"])
        mon, day, year = g[f"m{n}"], int(g[f"d{n}"]), int(g[f"y{n}"])
        month = int(mon) if mon.isdigit() else next(i for i, x in enumerate(MONTHS, 1) if x.startswith(mon.lower().rstrip(".")[:3]))
        wd = next((i for i, x in enumerate(DAYS) if g["wd"] and x.startswith(g["wd"].lower())), None)
        try:
            d = dt.date(year, month, day)
        except ValueError:
            d = None
        out.append(DateHit(m.start(), m.end(), d, wd, m[0]))
    return out


def find_events(text: str, names: dict[str, str] | None = None) -> list[tuple[int, int, str]]:
    """(start, end, key). `names` maps the reader's own deadline names to their keys."""
    taken: list[tuple[int, int, str]] = []
    rx = [(k, re.compile(rf"(?<!\w){re.escape(n)}(?!\w)", re.I)) for n, k in
          sorted((names or {}).items(), key=lambda x: -len(x[0])) if len(n) > 2]
    for key, r in [*rx, *_EVENT_RX]:
        for m in r.finditer(text):
            if all(m.end() <= s or m.start() >= e for s, e, _ in taken):
                about = key != "objections" and _ABOUT.search(text[max(0, m.start() - 50):m.start()])
                taken.append((m.start(), m.end(), "" if about else key))
    return sorted(t for t in taken if t[2])


def key_for(name: str) -> str:
    """The general deadline a typed name stands for, or nothing when the name says more than that."""
    ev = find_events(name)
    if len(ev) == 1 and not _FILLER.sub("", name[:ev[0][0]] + " " + name[ev[0][1]:]):
        return ev[0][2]
    return ""


def find_lengths(text: str) -> list[tuple[int, int, int | None]]:
    out = []
    for m in LENGTH.finditer(text):
        n = int(m["paren"] or m["num"] or NUMBERS[m["word"].lower()])
        unit = m["unit"].lower()
        out.append((m.start(), m.end(), None if unit.startswith("month") else n * (7 if unit.startswith("week") else 1)))
    return out


def sentences(text: str) -> list[tuple[int, int]]:
    """Sentences of the order. A line break inside a sentence is only a wrap; a table line stands alone."""
    cuts = {0, len(text)}
    for m in re.finditer(r"\n\s*\n|\n(?=\s*(?:\(?\d{1,2}[.)]|\(?[a-z]\)|[-•*]\s))", text):
        cuts.add(m.end())
    for m in re.finditer(r"[.;](?=[\s\"'”)]*\s)", text):
        nxt = text[m.end():].lstrip()[:1]
        line = text[max(0, m.start() - 12):m.end()]
        if m[0] == ";" or not _ABBREV.search(line) or (nxt.isupper() and re.search(r"[ap]\.m\.$", line, re.I)):
            cuts.add(m.end())
    at = 0
    lines = text.split("\n")
    for here, nxt in zip(lines, lines[1:], strict=False):
        at += len(here) + 1
        if DATE.search(here) and re.match(r"\s*(?:[A-Z\d]|$)", nxt) and (find_events(nxt) or _HEAD.match(nxt) or _ALL.search(nxt)):
            cuts.add(at)
        elif _HEAD.match(nxt) or here.strip() == here.strip().upper() and here.strip():
            cuts.add(at)
    c = sorted(cuts)
    return [part for a, b in zip(c, c[1:], strict=False) if text[a:b].strip() for part in _halves(text, a, b)]


def _halves(text: str, a: int, b: int) -> list[tuple[int, int]]:
    """A sentence that keeps one thing and changes another is read as two."""
    if not refuses_change(text[a:b]):
        return [(a, b)]
    for m in _TURN.finditer(text, a, b):
        left, right = text[a:m.start()], text[m.end():b]
        if _speaks(left) and _speaks(right) and refuses_change(left) != refuses_change(right):
            return [*_halves(text, a, m.end()), *_halves(text, m.end(), b)]
    return [(a, b)]


def _speaks(part: str) -> bool:
    return bool(refuses_change(part) or DATE.search(part) or LENGTH.search(part) or _OFF.search(part))


def sentence_at(text: str, start: int) -> tuple[int, int]:
    return next((s for s in sentences(text) if s[0] <= start < s[1]), (0, len(text)))


def is_old(clause: str, hit: DateHit) -> bool:
    """A date the sentence names only to say what it used to be."""
    if _OLD.search(clause[max(0, hit.start - 60):hit.start]):
        return True
    after = clause[hit.end:hit.end + 300]
    # "The trial set for May 17 is VACATED" takes May 17 off; it does not set it.
    if re.match(r"[^.;]{0,40}\b(?:is|are|was|be)\b[^.;]{0,20}\b(?:vacated|stricken|cancell?ed)\b", after, re.I):
        return True
    return bool(re.match(r"\s*(?:jury |bench )?(?:pre-?)?(?:trial|hearing|conference|deadline|setting|date)", after, re.I)
                and (_OFF.search(after) or find_dates(after)))


def refuses_change(clause: str) -> str:
    if _DENIED.search(clause):
        return "denied"
    if _ASKED.search(clause) and not re.search(r"\bgranted\b", clause, re.I):
        return "asked"
    return "kept" if _KEEP.search(clause) else ""


def scope(clause: str) -> re.Match | None:
    return _ALL.search(clause)


def read_order(text: str, names: dict[str, str] | None = None) -> Reading:
    if len(DATE.findall(text)) > MAX_DATES:
        raise TooMuch(f"This text has more than {MAX_DATES} dates. Paste only the order.")
    ops: list[Op] = []
    unread: list[Unread] = []
    order_date = None
    for a, b in sentences(text):
        c = text[a:b]
        hits = find_dates(c)
        if _HEAD.match(c):
            order_date = next((h.date for h in hits if h.date), order_date)
            continue
        found, missed = _read_sentence(c, hits, names)
        lead = len(c) - len(c.lstrip())
        clause = " ".join(c.split())
        for o in found:
            o.clause, o.start, o.end = clause, a + lead, a + len(c.rstrip())
            o.name = o.name or NAMES.get(o.key, "")
        ops += found
        unread += [Unread(a + s, a + e, d, clause, why) for s, e, d, why in missed]
    return Reading(ops, unread, order_date)


def _read_sentence(c: str, hits: list[DateHit], names) -> tuple[list[Op], list[tuple]]:
    events = find_events(c, names)
    keys = list(dict.fromkeys(k for _, _, k in events))
    lengths = find_lengths(c)
    refusal = refuses_change(c)
    all_of = scope(c)

    if refusal == "denied":
        return [Op("keep", k) for k in keys], []
    if refusal == "asked":
        return [], [(h.start, h.end, h.date, "The sentence reports what a party asked for, not what the court ordered.")
                    for h in hits if not is_old(c, h)]
    if refusal == "kept":
        if all_of:
            return [Op("keep_all")], []
        if len(hits) == 1 and len(keys) == 1:
            return [Op("keep", keys[0], date=hits[0].date)], []
        return [Op("keep", k) for k in keys], [(h.start, h.end, h.date, "The sentence says something stays, but not clearly what.") for h in hits]
    if _STAY.search(c):
        return [Op("stay")], []
    if all_of and (_OFF.search(c) or lengths and _LONGER.search(c)):
        cut = _EXCEPT.search(c)
        out = list(dict.fromkeys(k for s, _, k in events if cut and s > cut.start()))
        inside = any(k in SETTINGS and k not in out for k in keys)
        if _OFF.search(c):
            return [Op("vacate_all", excepted=out, settings=True)], []
        if lengths[0][2] is None:
            return [], [(lengths[0][0], lengths[0][1], None, "An extension in months has no fixed length. Enter the new dates by hand.")]
        return [Op("shift_all", days=lengths[0][2], excepted=out, settings=inside)], []

    new = [h for h in hits if not is_old(c, h)]
    ops, missed = [], []

    for s, e, days in lengths:
        anchor, direction, end = _anchor(c, e, events)
        own = [x for x in events if not (e <= x[0] < end)]
        if anchor and days is not None:
            key = _target(c, own, s, end)
            if key:
                ops.append(Op("count", key, days=days, direction=direction, anchor=anchor))
            else:
                missed.append((s, end, None, "The order counts days here, but names no deadline this reader knows."))
        elif _LONGER.search(c) and not new and re.search(r"\b(?:by|for|an? additional|of)\s+(?:an? )?(?:additional |period of )*$", c[:s], re.I):
            if days is None:
                missed.append((s, e, None, "An extension in months has no fixed length. Enter the new date by hand."))
            elif keys:
                ops += [Op("shift", k, days=days) for k in _joined(c, events, s)]
        elif not new and re.search(r"\b(?:within|later than|least)\s+(?:an? )?$", c[:s], re.I):
            missed.append((s, e, None, "The order counts days here, but from something this calendar does not hold."))

    if new:
        for h in new:
            if h.date is None:
                missed.append((h.start, h.end, None, f"{h.raw} is not a date on the calendar."))
                continue
            prev_end = max([x.end for x in hits if x.end <= h.start], default=0)
            nxt_start = min([x.start for x in new if x.start >= h.end], default=len(c))
            before = [x for x in events if prev_end <= x[0] < h.start]
            after = [x for x in events if h.end <= x[0] < nxt_start]
            # "currently set for X, is reset to Y": the event stands before the old date.
            if not before and any(is_old(c, x) for x in hits if x.end <= h.start):
                before = [x for x in events if x[0] < h.start]
            if before:
                got = _joined(c, before, h.start)
            elif after:
                got = [after[0][2]]
            else:
                got = []
            for k in got:
                ops.append(Op("set", k, date=h.date, weekday=h.weekday))
            if not got:
                missed.append((h.start, h.end, h.date, "No deadline this reader knows is named with this date."))
    elif _OFF.search(c) and keys:
        ops += [Op("vacate", k) for k in keys]
    return ops, missed


def _joined(c: str, events: list[tuple[int, int, str]], upto: int) -> list[str]:
    """The last deadline named before a position, with those it is joined to by a comma or 'and'."""
    ev = [x for x in events if x[0] < upto]
    if not ev:
        return [events[0][2]] if events else []
    got = [ev[-1]]
    for x in reversed(ev[:-1]):
        if not _JOIN.match(c[x[1]:got[-1][0]]):
            break
        got.append(x)
    return list(dict.fromkeys(k for _, _, k in reversed(got)))


def _anchor(c: str, end: int, events) -> tuple[str, str, int]:
    m = re.match(rf"\s*(?:after|of|from|following)\s+{_THIS_ORDER}", c[end:], re.I)
    if m:
        return "order", "after", end + m.end()
    m = re.match(r"\s*(before|prior to|after|following)\s+(?:the\s+)?(?:date of\s+|start of\s+|first day of\s+)?", c[end:], re.I)
    if m:
        at = end + m.end()
        for s, e, k in events:
            if s == at:
                return k, "before" if m[1].lower() in ("before", "prior to") else "after", e
    return "", "", end


def _target(c: str, events, start: int, end: int) -> str:
    before = [x for x in events if x[1] <= start]
    after = [x for x in events if x[0] >= end]
    return before[-1][2] if before else after[0][2] if after else ""

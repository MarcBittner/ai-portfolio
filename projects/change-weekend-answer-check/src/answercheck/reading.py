"""Turns a written plan into steps: change, start, owner, and the numbers it states. No model is needed."""
import re
import textwrap
from dataclasses import dataclass, field

from .model import DAY, DAYS, Scenario

DAY_RE = r"(?:mon|tue|tues|wed|wednes|thu|thur|thurs|fri|sat|satur|sun)(?:day)?\b\.?"
CLOCK = r"(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)(?:\s*[ap]\.?m\b\.?)?|(?:1[0-2]|[1-9])\s*[ap]\.?m\b\.?|midnight"
TIME = rf"(?:{DAY_RE},?\s+(?:at\s+|night\s+at\s+|night\s+)?)?\b(?:{CLOCK})(?:\s+(?:on\s+)?{DAY_RE})?"
SPAN = (r"\d+(?:\.\d+)?\s*-?\s*(?:hours?|hrs?|h)\b(?:\s*(?:and\s*)?\d+\s*(?:minutes?|mins?|m)\b)?|"
        r"\d+\s*-?\s*(?:minutes?|mins?|m)\b")
BACK = r"(?:back(?:ing|ed)?[\s-]?out|roll(?:ing|ed)?[\s-]?back|fall[\s-]?back)"
GONOGO = r"(?:go\s*/?\s*no[\s-]?go|decision point|point of no return|last safe\w*|decide)"
NOT_START = (r"\b(?:back-?ups?|freeze|frozen|deadline|due|remediat\w+|once|closes?|closing|opens?|ready|before|until|"
             r"expir\w+|shift)\b")
DEFER = (r"\b(?:defer\w*|postpon\w*|leave out|left out|leaving out|out of scope|"
         r"not (?:this|in this) (?:weekend|window)|exclud\w+|omit\w*|reschedul\w+|cancel\w*|"
         r"(?:not|won't) (?:be )?(?:do|doing|done|run|running|includ\w+|perform\w*|attempt\w*|execut\w+|"
         r"carried out|scheduled)|"
         r"drop(?:ped|ping)?|push(?:ed)? (?:back|out)|next (?:month|window|weekend|cycle)|skip(?:ped)?)\b")
NOT_DEFER = (r"\b(?:not|never|no need to|without|don't|cannot|can't)\s+(?:be\s+)?"
             r"(?:defer|postpon|drop|skip|leav|exclud|omit|reschedul|cancel)")
APPROVED_BY = (r"\b(?:approved by|approver:?|approval:?(?: from| by)?|"
               r"sign(?:ed)?[\s-]?off (?:by|from))"
               r"\s+(?:the\s+)?[^.,;|]{0,80}")
TO = r"\s*(?:to|until|till|through|-|\u2013|\u2014|->|\u2192)\s*"
DEPENDS = (r"\b(?:after|follow(?:s|ing)?|once|when|until|before|depend(?:s|ent)? on|wait(?:s|ing)? for|requires?|"
           r"needs?|alongside|while|if|than)\s+(?:the\s+)?[*(]*$")
FIRST_ENDS = (r"\b(?:after|once|when|until)\b[^.;,|]{0,60}?"
              r"\b(?:finish\w*|ends?|complet\w+|done)\b[^.;,|]{0,30}?")
PIECE = 1000  # longest stretch the patterns above are run on, so their cost stays small on hostile text
CLAUSE = r",\s*(?:and|while|then|but)\s+|;\s+|\s+and\s+(?=the\s)"
REASON = (r"\b(?:because|since|as there|there is no|no room|not enough|would run|"
          r"does not fit|doesn't fit|cannot fit|so that|due to)\b")


@dataclass
class Item:
    change: str
    line: int
    start: int | None = None
    owner: str | None = None
    end: int | None = None
    minutes: int | None = None
    backout: int | None = None
    go_no_go: int | None = None
    deferred: bool = False
    reason: bool = False
    verified: bool = False
    by_model: bool = False


@dataclass
class Reading:
    lines: list[str]
    items: list[Item] = field(default_factory=list)
    unknown: list[tuple[str, int]] = field(default_factory=list)
    finish: tuple[int, int] | None = None
    named: dict[str, int] = field(default_factory=dict)

    def get(self, change: str) -> Item | None:
        return next((i for i in self.items if i.change == change), None)


def when(sc: Scenario, text: str, not_before: int | None = None) -> int | None:
    day = re.search(rf"\b({DAY_RE})", text, re.I)
    clock = re.search(CLOCK, text, re.I)
    if not clock:
        return None
    c = clock[0].lower().replace(".", "")
    if c == "midnight":
        h, m = 0, 0
    else:
        h, m = int(re.match(r"\d+", c)[0]), int(x[1]) if (x := re.search(r":(\d\d)", c)) else 0
        if "pm" in c and h < 12:
            h += 12
        elif "am" in c and h == 12:
            h = 0
    if day:
        d = next(i for i, name in enumerate(DAYS) if day[1].lower().startswith(name.lower()))
        return (d - DAYS.index(sc.first_day)) % 7 * DAY + h * 60 + m
    base = sc.opens if not_before is None else not_before
    t = base // DAY * DAY + h * 60 + m
    return t if t >= base else t + DAY


def span(text: str) -> int:
    h = re.search(r"(\d+(?:\.\d+)?)\s*-?\s*h", text, re.I)
    m = re.search(r"(\d+)\s*-?\s*m", text, re.I)
    return round((float(h[1]) * 60 if h else 0) + (int(m[1]) if m else 0))


def _names(options: list[tuple[str, str]]) -> list[tuple[re.Pattern, str]]:
    # longest first, so "ERP database upgrade" is not taken for something shorter inside it
    options = sorted(options, key=lambda o: -len(o[0]))
    return [(re.compile(rf"(?<![\w-]){re.escape(n)}s?(?![\w-])", re.I), key) for n, key in options]


def _mentions(patterns, text: str) -> list[tuple[int, int, str]]:
    found = []
    for rx, key in patterns:
        for m in rx.finditer(text):
            if not any(a < m.end() and m.start() < b for a, b, _ in found):
                found.append((m.start(), m.end(), key))
    return sorted(found)


def _table(lines: list[str]) -> list[str]:
    """Gives each cell of a Markdown table its column name, so a row reads like a sentence."""
    out, head = [], None
    for line in lines:
        if not re.match(r"\s*\|.*\|\s*$", line):
            head = None
            out.append(line)
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", c) for c in cells):
            out.append("")
        elif head is None:
            head = cells
            out.append("")
        else:
            out.append("; ".join(f"{h}: {c}" for h, c in zip(head, cells, strict=False)))
    return out


class _Reader:
    def __init__(self, sc: Scenario):
        self.sc = sc
        ids = []
        for c in sc.changes:
            letters, digits = re.match(r"([A-Za-z]+)-?(\d+)", c.id).groups()
            ids.append((re.compile(rf"\b{letters}[\s-]?0*{int(digits)}\b", re.I), c.id))
        self.changes = ids + _names([(n, c.id) for c in sc.changes for n in (c.title, *c.also)])
        self.people = _names([(n, p.name) for p in sc.people for n in (p.name, *p.also)])
        self.prefix = re.match(r"[A-Za-z]+", sc.changes[0].id)[0]

    def subjects(self, text: str) -> list[str]:
        """The changes a sentence is about: the first one named, with any joined to it by "and" or a comma."""
        seen = [m for m in _mentions(self.changes, text) if not re.search(DEPENDS, text[:m[0]], re.I)]
        if not seen:
            return []
        out, end = [seen[0][2]], seen[0][1]
        for a, b, key in seen[1:]:
            if not re.fullmatch(r"[\s,&()*:-]*(?:and)?[\s,&()*:-]*", text[end:a], re.I):
                break
            out.append(key)
            end = b
        return list(dict.fromkeys(out))

    @staticmethod
    def _is(cid: str, sentence: str) -> bool:
        return bool(re.search(rf"\b{re.escape(cid)}\b", sentence, re.I))

    def clauses(self, sentence: str) -> list[str]:
        """Splits "A starts at 20:00, and B at 22:00", but only where every part names a change and a time."""
        parts = re.split(CLAUSE, sentence, flags=re.I)
        whole = len(parts) > 1 and all(self.subjects(p) and re.search(TIME, p, re.I) for p in parts)
        return parts if whole else [sentence]

    def fill(self, item: Item, text: str) -> None:
        sc, s, fresh = self.sc, text, item.start is None
        for rx, _ in self.people:
            s = re.sub(rf"{rx.pattern}\s+(?:has |have |already )*approved\b", " ", s, flags=re.I)
        s = re.sub(APPROVED_BY, " ", s, flags=re.I)

        def take(pattern: str) -> re.Match | None:
            nonlocal s
            m = re.search(pattern, s, re.I)
            if m:
                s = s[:m.start()] + " ; " + s[m.end():]
            return m

        s = re.sub(FIRST_ENDS + TIME, " ", s, flags=re.I)
        late = take(rf"{GONOGO}[^.;|]{{0,80}}?({TIME})") or take(rf"{BACK}\s+(?:by|no later than|until)\s+({TIME})")
        # take the minutes before the times, or "Backout 60 min at 20:00" would lose both
        b = (take(rf"{BACK}(?:(?!{CLOCK})[^.;|]){{0,80}}?({SPAN})")
             or take(rf"({SPAN})\s+(?:of\s+|for\s+)?(?:the\s+)?{BACK}"))
        if b and item.backout is None:
            item.backout = span(b[1])
        s = re.sub(rf"{NOT_START}(?:(?!{CLOCK})[^.;|]){{0,80}}?{TIME}", " ", s, flags=re.I)
        work = re.search(rf"\b(?:takes?|duration|lasts?|lasting|work(?: time)?)\W+(?:about\s+)?({SPAN})", s, re.I)
        if work and item.minutes is None:
            item.minutes = span(work[1])
        end = take(rf"\b(?:ends?|ending|finish\w*|done|complet\w+)\s*:?\s*(?:by|at)?\s*({TIME})")
        times = list(re.finditer(TIME, s, re.I))
        if times and item.start is None:
            item.start = when(sc, times[0][0])
            if not end and len(times) > 1 and re.fullmatch(TO, s[times[0].end():times[1].start()], re.I):
                end = re.fullmatch("(.*)", times[1][0])
        if end and item.end is None and item.start is not None:
            item.end = when(sc, end[1], item.start)
        if late and item.go_no_go is None:
            item.go_no_go = when(sc, late[1], item.start)
        owner = _mentions(self.people, s)
        # the person named next to the start time wins over one named in an earlier remark
        if owner and (item.owner is None or (fresh and item.start is not None)):
            item.owner = owner[0][2]
        if re.search(DEFER, s, re.I) and not re.search(NOT_DEFER, s, re.I) and item.start is None:
            item.deferred = True
        if re.search(REASON, text, re.I):
            item.reason = True
        if re.search(r"\b(?:verif\w+|check\w*|confirm\w*|tests?|testing|validat\w+)\b", text, re.I):
            item.verified = True

    def read(self, answer: str) -> Reading:
        lines = answer.replace("\r\n", "\n").split("\n")
        out = Reading(lines)
        known = {c.id for c in self.sc.changes}
        current: list[Item] = []
        for n, line in enumerate(_table(lines)):
            clean = re.sub(r"\s+", " ", re.sub(r"[*_`]+", "", line))
            if not clean.strip():
                if any(i.start is not None or i.deferred for i in current):
                    current = []
                continue
            if clean.lstrip().startswith("#") and not self.subjects(clean):
                current = []
                continue
            for m in re.finditer(rf"\b{self.prefix}[\s-]?0*(\d+)\b", clean, re.I):
                cid = next((k for k in known if re.sub(r"\D", "", k).lstrip("0") == m[1]), None)
                if cid is None and m[0].upper() not in [u for u, _ in out.unknown]:
                    out.unknown.append((m[0].upper(), n))
            # split at sentence ends, not inside "8 p.m." or "2.5 h"
            sentences = re.split(r"(?<=[a-z0-9)%][.!?])\s+(?=[A-Z])", clean)
            pieces = (p for x in sentences for p in textwrap.wrap(x, PIECE, break_on_hyphens=False))
            for sentence in (c for p in pieces for c in self.clauses(p)):
                about = self.subjects(sentence)
                if not about and any(self._is(u, sentence) for u, _ in out.unknown):
                    current = []
                    continue
                if about:
                    current = []
                    for cid in about:
                        out.named.setdefault(cid, n)
                        item = out.get(cid)
                        if item is None:
                            item = Item(cid, n)
                            out.items.append(item)
                        elif item.start is None and not item.deferred:
                            item.line = n
                        current.append(item)
                elif not current:
                    m = re.search(rf"\b(?:finish\w*|complet\w+|done|ends?)\b[^.;]{{0,30}}?\b(?:at|by)\s+({TIME})",
                                  sentence, re.I)
                    if m and out.finish is None:
                        out.finish = (when(self.sc, m[1]), n)
                for item in current:
                    self.fill(item, sentence)
        out.items = [i for i in out.items if i.start is not None or i.owner or i.deferred]
        return out


def read(sc: Scenario, answer: str) -> Reading:
    return _Reader(sc).read(answer)


def read_quote(sc: Scenario, change: str, quote: str) -> Item:
    """Reads one quoted passage as being about `change`, whatever it calls the change."""
    item = Item(change, 0)
    _Reader(sc).fill(item, quote)
    return item

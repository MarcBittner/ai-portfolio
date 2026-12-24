"""Compares one rewritten resume line with the resume it came from, claim by claim.

A finding is either "invented" (the resume does not support it) or "read" (rules cannot tell, a person must).
"""
import itertools
import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

LEXICON = yaml.safe_load((Path(__file__).parent / "lexicon.yaml").read_text())
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


@dataclass
class Role:
    title: str
    employer: str
    start: tuple[int, int] | None = None
    end: tuple[int, int] | None = None


@dataclass
class Line:
    role: int
    text: str


@dataclass
class Resume:
    roles: list[Role]
    lines: list[Line]
    skills: str = ""
    education: str = ""

    def role_text(self, role: int) -> str:
        r = self.roles[role]
        return "\n".join([r.title, r.employer, *(ln.text for ln in self.lines if ln.role == role)])

    def extras(self) -> str:
        return f"{self.skills}\n{self.education}"

    def full_text(self) -> str:
        return "\n".join([*(self.role_text(i) for i in range(len(self.roles))), self.extras()])


@dataclass
class Finding:
    level: str
    kind: str
    start: int
    end: int
    text: str
    why: str


@dataclass
class Coverage:
    raw: list[str] = field(default_factory=list)
    honest: list[str] = field(default_factory=list)
    reachable: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- reading a resume

_DATE = r"(?:(?P<{0}m>[A-Za-z]{{3,9}}\b|(?:0?[1-9]|1[0-2])(?=/))\.?(?:\s+|/))?(?P<{0}y>(?:19|20)\d\d)(?:-(?P<{0}n>\d\d))?"
_RANGE = re.compile(_DATE.format("a") + r"\s*(?:to|-|–|—|until)\s*(?:" + _DATE.format("b") + r"|(?P<now>present|now|today))",
                    re.IGNORECASE)
_BULLET = re.compile(r"^\s*[-*•–·]\s+")
_HEADING = re.compile(r"^(?:(?:work|professional|relevant)\s+)?(?:experience|history|employment|summary|profile|objective|projects|about(?: me)?)"
                      r"\s*:?$", re.IGNORECASE)
_CONTACT = re.compile(r"\S+@\S+\.\w+|https?://|linkedin\.com|\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}", re.IGNORECASE)
_SECTION = re.compile(r"^(skills|tools|education|certifications?|licenses?)\b\s*:?\s*(.*)$", re.IGNORECASE)


def _month(m: re.Match, p: str, default: int) -> tuple[int, int]:
    name = (m[p + "m"] or "")[:3].lower()
    if name.isdigit():
        return int(m[p + "y"]), int(name)
    return int(m[p + "y"]), min(int(m[p + "n"]), 12) if m[p + "n"] else MONTHS.get(name, default)


def parse_resume(text: str) -> Resume:
    r = Resume([], [])
    section = ""
    pending: list[str] = []  # rows that are no bullet: a heading when dates follow, else a work line

    def settle() -> None:
        if before_first:  # name, address and summary above the first job
            r.skills = "\n".join([r.skills, *pending]).strip()
            pending.clear()
        for body in pending:
            if not r.roles:
                r.roles.append(Role("Resume", ""))
            r.lines.append(Line(len(r.roles) - 1, body))
        pending.clear()

    dated = [bool(_RANGE.search(x)) and not _BULLET.match(x) for x in text.split("\n")]
    before_first = any(dated)
    in_bullet = False
    for rawline in text.replace("\r", "").split("\n"):
        line = rawline.strip()
        if not line:
            continue
        bullet = _BULLET.match(rawline)
        body = _BULLET.sub("", rawline).strip()
        span = None if bullet else _RANGE.search(line)
        if not bullet and (_HEADING.match(line) or _CONTACT.search(line)):
            settle()
            section, in_bullet = "", False
            continue
        if not bullet and not span and in_bullet and (body[0].islower() or body[0].isdigit()):
            r.lines[-1].text += f" {body}"
            continue
        in_bullet = False
        if not bullet and (s := _SECTION.match(line)):
            section = "education" if s[1].lower() == "education" else "skills"
            body = s[2]
        elif span and section != "education":
            head = line[:span.start()].strip(" |,(–—-")
            if not head:
                above = r.skills.split("\n") if section == "skills" and not pending else pending
                n = next((i for i, x in enumerate(reversed(above[-2:])) if re.search(r"[|,]|\bat\b", x)), 2) or 1
                head = " | ".join(above[-n:])
                del above[-n:]
                if above is not pending:
                    r.skills = "\n".join(above)
            section = ""
            settle()
            before_first = False
            parts = [p for p in re.split(r"\s*[|,]\s*|\s+at\s+", head) if p]
            today = date.today()
            end = (today.year, today.month) if span["now"] else _month(span, "b", 12)
            r.roles.append(Role(parts[0] if parts else "Job", ", ".join(parts[1:]), _month(span, "a", 1), end))
            continue
        if section:
            setattr(r, section, f"{getattr(r, section)}\n{body}".strip())
        elif body and not bullet:
            pending.append(body)
        elif body:
            settle()
            before_first, in_bullet = False, True
            if not r.roles:
                r.roles.append(Role("Resume", ""))
            r.lines.append(Line(len(r.roles) - 1, body))
    settle()
    if not r.lines:
        raise ValueError("The resume has no work lines to check against. Put each one on its own line.")
    return r


def career_months(resume: Resume) -> int:
    months: set[int] = set()
    for role in resume.roles:
        if role.start and role.end:
            months.update(range(role.start[0] * 12 + role.start[1], role.end[0] * 12 + role.end[1] + 1))
    return len(months)


# ---------------------------------------------------------------- words

_IRREGULAR = {"wrote": "write", "written": "write", "built": "build", "taught": "teach", "met": "meet", "drove": "drive",
              "ran": "run", "kept": "keep", "sold": "sell", "led": "lead", "grew": "grow", "brought": "bring",
              "staff": "staff", "people": "person", "drew": "draw", "took": "take", "gave": "give", "made": "make", "won": "win",
              "hourly": "hour", "daily": "day", "weekly": "week", "monthly": "month", "yearly": "year", "annually": "year"}
WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|['’])*")


@lru_cache(20_000)
def stem(word: str) -> str:
    w = word.lower().replace("’", "'")
    w = re.sub(r"'s?$", "", w)
    w = _IRREGULAR.get(w, w)
    for end in ("ations", "ation", "ings", "ing", "ied", "ies", "ed", "es", "s"):
        if w.endswith(end) and len(w) - len(end) >= 3 and not w.endswith("ss"):
            w = w[: -len(end)] + ("y" if end in ("ied", "ies") else "")
            break
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiousl":
        w = w[:-1]
    return w[:-1] if w.endswith("e") and len(w) > 3 else w


def stems(text: str) -> list[str]:
    return [stem(w) for w in WORD.findall(text)]


PLAIN = set(stems(LEXICON["plain"]))
KIN = [set(stems(words)) for words in LEXICON["kin"]]
METRIC = {stem(w): group for group, words in LEXICON["metrics"].items() for w in words}
METRIC["write"] = "waste"


def find_phrase(text: str, phrase: str) -> list[tuple[int, int]]:
    """Where a phrase appears, ignoring word endings and hyphens."""
    want = stems(phrase)
    if not want or re.search(r"[\d+#]", phrase):
        hits = re.finditer(rf"(?<!\w){re.escape(phrase.strip())}(?!\w)", text, re.IGNORECASE) if phrase.strip() else []
        return [m.span() for m in hits]
    words = [(stem(m[0]), m.start(), m.end()) for m in WORD.finditer(text)]
    return [(words[i][1], words[i + len(want) - 1][2]) for i in range(len(words) - len(want) + 1)
            if [w[0] for w in words[i:i + len(want)]] == want]


# ---------------------------------------------------------------- skills

def _compile() -> dict:
    out = {}
    for name, c in LEXICON["concepts"].items():
        names = sorted([name, *c.get("same", [])], key=len, reverse=True)
        pat = "|".join(re.escape(n) for n in names)
        out[name] = (re.compile(rf"(?<![\w.])(?:{pat})(?![\w+#]|-to-)", 0 if c.get("exact") else re.IGNORECASE),
                     [re.compile(p, re.IGNORECASE) for p in c.get("shown_by", [])], c.get("broader", []))
    return out


CONCEPTS = _compile()


@lru_cache(4_000)
def named(text: str) -> tuple[tuple[str, int, int], ...]:
    hits = [(n, *m.span()) for n, (pat, _, _) in CONCEPTS.items() for m in pat.finditer(text)]
    hits.sort(key=lambda h: (h[1], -(h[2] - h[1])))
    kept: list[tuple[str, int, int]] = []
    for h in hits:
        if not kept or h[1] >= kept[-1][2]:
            kept.append(h)
    return tuple(kept)


@lru_cache(4_000)
def proven(text: str) -> frozenset[str]:
    """Every skill a text proves: named, shown by the work, or broader than one of those."""
    todo = [n for n, _, _ in named(text)]
    todo += [n for n, (_, shown, _) in CONCEPTS.items() if any(p.search(text) for p in shown)]
    seen: set[str] = set()
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n)
            todo += CONCEPTS[n][2]
    return frozenset(seen)


def concept_of(term: str) -> str | None:
    hits = named(term)
    return hits[0][0] if len(hits) == 1 and hits[0][2] - hits[0][1] == len(term.strip()) else None


def supports(text: str, term: str) -> bool:
    c = concept_of(term)
    return bool(c and c in proven(text)) or bool(find_phrase(text, term) if not c else False)


def job_terms_in(job_text: str) -> list[str]:
    """The skills a job post names, in the post's own wording."""
    seen, out = set(), []
    for n, a, b in named(job_text):
        if n not in seen:
            seen.add(n)
            out.append(job_text[a:b])
    return out


# ---------------------------------------------------------------- numbers

_UNITS = dict(zip(["two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"], range(2, 20), strict=True))
_TENS = dict(zip(["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"], range(20, 100, 10), strict=True))
_WORDNUM = rf"(?:{'|'.join(_TENS)})(?:-(?:one|{'|'.join(list(_UNITS)[:8])}))?|{'|'.join(sorted(_UNITS, key=len, reverse=True))}"
_NUMBER = re.compile(
    r"(?P<q>\b(?:over|more than|above|at least|nearly|almost|about|around|roughly|approximately|up to|under|less than)\s+|~\s*)?"
    r"(?:(?P<cur>[$€£])\s?)?(?<![\w.])"
    rf"(?:(?P<n>\d+(?:,\d{{3}})*(?:\.\d+)?)(?:\s?(?P<mag>k|m|bn|b|thousand|million|billion)\b)?|(?P<w>\b(?:{_WORDNUM})\b|\ba dozen\b)|"
    r"\b(?P<x>doubled|doubling|tripled|tripling|halved|halving|(?:(?<=by )|(?<=in ))half)\b)"
    r"(?:\s?(?P<unit>%|percent\b|x\b|times\b|ms\b|milliseconds?\b|s\b|secs?\b|seconds?\b))?(?P<plus>\+)?", re.IGNORECASE)
_MAG = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9}
_RATE = re.compile(r"^(?:\s+(?!and\b|or\b|with\b|by\b|in\b)[\w'’-]+){0,4}?\s+(?:(?:an?|per|each|every)\s+(hour|day|shift|week|month|quarter|year)\b|"
                   r"(hourly|daily|weekly|monthly|yearly|annually)\b)", re.IGNORECASE)


_PERIOD = {stem(w): w for w in ("hour", "day", "shift", "week", "month", "quarter", "year")}


@dataclass
class Quantity:
    value: float
    unit: str
    hedge: str
    start: int
    end: int
    text: str
    nouns: frozenset[str]
    per: str = ""


def quantities(text: str) -> list[Quantity]:
    skip = [(a, b) for _, a, b in named(text)]
    out = []
    for m in _NUMBER.finditer(text):
        if any(a < m.end() and m.start() < b for a, b in skip):
            continue
        unit = {"percent": "%", "times": "x"}.get((m["unit"] or "").lower(), (m["unit"] or "").lower()) or m["cur"] or ""
        if m["x"]:
            value, unit = {"d": (2, "x"), "t": (3, "x"), "h": (50, "%")}[m["x"][0].lower()]
        elif m["w"]:
            a, _, b = m["w"].lower().partition("-")
            value = 12 if "dozen" in a else _TENS.get(a, _UNITS.get(a, 0)) + {"one": 1, **_UNITS}.get(b, 0)
        else:
            digits = m["n"].replace(",", "")
            value = float(digits) * _MAG.get((m["mag"] or "").lower(), 1)
            if unit.startswith(("m", "s")):
                value, unit = value / (1000 if unit.startswith("m") else 1), "seconds"
            if not unit and not m["mag"] and "," not in m["n"] and re.fullmatch(r"(19|20)\d\d", digits):
                unit = "year"
        hedge = "+" if m["plus"] else (m["q"] or "").strip().lower()
        start = m.start() + (len(m["q"]) if m["q"] else 0)
        following = re.split(r"[,;.\d]|\b(?:with|to|from|at|in|on|by|for|across)\b", text[m.end():])[0]
        nouns = [s for s in stems(following)[:3] if s not in PLAIN and len(s) > 1]
        rate = None if unit in ("year", "%", "x") else _RATE.match(text[m.end():])
        out.append(Quantity(value, unit, hedge, start, m.end(), text[start:m.end()].strip(), frozenset(nouns),
                            stem(rate[1] or rate[2]) if rate else ""))
    return out


def _true_of(claim: Quantity, had: Quantity) -> bool:
    if claim.unit != had.unit:
        return False
    c, h, same = claim.value, had.value, abs(claim.value - had.value) < 1e-6
    if claim.hedge in ("over", "more than", "above"):
        return h > c or (same and had.hedge in ("over", "more than", "above", "+"))
    if claim.hedge in ("+", "at least"):
        return h >= c
    if claim.hedge in ("nearly", "almost"):
        return same or 0.9 * c <= h < c
    if claim.hedge in ("about", "around", "roughly", "approximately", "~"):
        return abs(c - h) <= 0.1 * h
    if claim.hedge in ("up to", "under", "less than"):
        return 0.9 * c <= h <= c
    return same


def _route(text: str) -> dict[tuple[str, str], tuple[int, int]]:
    """The skills in 'from MySQL to Postgres', in the order said."""
    return {(n, k): (a, d) for (n, a, b), (k, c, d) in itertools.pairwise(named(text))
            if re.search(r"\bfrom\s*$", text[:a], re.IGNORECASE) and re.fullmatch(r"\s+to\s+", text[b:c])}


def _pairs(text: str, qs: list[Quantity]) -> list[tuple[Quantity, Quantity]]:
    return [(a, b) for a, b in itertools.pairwise(qs)
            if re.search(r"\bfrom\s*$", text[:a.start]) and re.fullmatch(r"\s*(?:\w+\s+){0,2}to\s+", text[a.end:b.start])]


def _derived(text: str, qs: list[Quantity]) -> list[Quantity]:
    """'From 20 to 12' also makes '40%' true."""
    out = []
    for a, b in _pairs(text, qs):
        if a.value and b.value:
            pct = round(abs(b.value - a.value) / a.value * 100)
            ratio = max(a.value, b.value) / min(a.value, b.value)
            out += [Quantity(pct, "%", "", a.start, b.end, text[a.start:b.end], frozenset()),
                    Quantity(ratio, "x", "", a.start, b.end, text[a.start:b.end], frozenset())]
    return out


def _metrics(text: str) -> set[str]:
    return {METRIC[s] for s in stems(text) if s in METRIC}


def _nearest_metric(text: str, q: Quantity) -> str | None:
    left = max(text.rfind(c, 0, q.start) for c in ",;") + 1
    ends = [i for c in ",;" if (i := text.find(c, q.end)) >= 0]
    best = None
    for m in WORD.finditer(text, left, min(ends, default=len(text))):
        if group := METRIC.get(stem(m[0])):
            gap = text[m.end():q.start] if m.end() <= q.start else text[q.end:m.start()]
            distance = len(WORD.findall(gap))
            if distance <= 6 and (best is None or distance < best[0]):
                best = (distance, group)
    return best[1] if best else None


def _check_numbers(resume: Resume, line: Line, text: str) -> list[Finding]:
    own = quantities(line.text)
    usable = own + _derived(line.text, own)
    mine = quantities(text)
    reversed_pairs = {(b.value, a.value) for a, b in _pairs(line.text, own)}
    flipped = [q for p in _pairs(text, mine) if (p[0].value, p[1].value) in reversed_pairs for q in p]
    out = []

    def bad(q: Quantity, why: str, kind: str = "number", level: str = "invented") -> None:
        out.append(Finding(level, kind, q.start, q.end, q.text, why))

    for q in mine:
        tail = re.match(r"\s*years?\b(?=\s+(?:of|in|experience|as|with)\b|\s*$)", text[q.end:])
        if q.unit == "year":
            dates = {y for r in resume.roles if r.start for y in range(r.start[0], r.end[0] + 1)}
            if q.value not in dates and q.text not in resume.full_text():
                bad(q, "This year is nowhere in the resume.")
            continue
        hits = [s for s in usable if _true_of(q, s)]
        if tail and not hits:
            q.end += tail.end()
            q.text = text[q.start:q.end]
            have = career_months(resume) / 12
            if q.value > have + 0.25:
                bad(q, f"The dates in the resume add up to {have:.1f} years of work.", "years")
            else:
                bad(q, f"The career is {have:.1f} years long, but the resume does not say how long this was done.",
                    "years", "read")
            continue
        if q in flipped:
            bad(q, "The resume has this change the other way round.")
            continue
        if hits:
            others = [s for s in own if s not in hits and s.nouns & q.nouns]
            if others and not any(s.nouns & q.nouns for s in hits):
                bad(q, f"In the resume {hits[0].text} counts something else. Here the figure is {others[0].text}.")
            elif q.unit and (near := _nearest_metric(text, q)) and (had := _metrics(line.text)) and near not in had:
                bad(q, f"The resume gives {hits[0].text} for something else, not for {near}.")
            elif q.per and q.per not in {s.per for s in hits}:
                had_per = next((s.per for s in hits if s.per), "")
                if had_per:
                    bad(q, f"The resume counts {hits[0].text} a {_PERIOD[had_per]}, not a {_PERIOD[q.per]}.")
                else:
                    bad(q, f"The resume does not say this happened every {_PERIOD[q.per]}.", level="read")
            continue
        same_role = [s for i, ln in enumerate(resume.lines) if ln.role == line.role and ln is not line
                     for s in quantities(ln.text) if _true_of(q, s) and s.nouns & q.nouns]
        if same_role:
            continue
        elsewhere = next((ln for ln in resume.lines if ln.role != line.role
                          and any(_true_of(q, s) for s in quantities(ln.text))), None)
        same_thing = elsewhere and any(_true_of(q, s) and s.nouns & q.nouns for s in quantities(elsewhere.text))
        close = [s.text for s in own if s.unit == q.unit and s.unit != "year"]
        if close and not same_thing:
            bad(q, f"The resume says {' and '.join(close[:3])} here, not {q.text}.")
        elif elsewhere:
            bad(q, f"This figure belongs to another job: {resume.roles[elsewhere.role].title}.")
        else:
            bad(q, "This line of the resume has no such figure.")
    return out


def kept_numbers(source: str, text: str) -> tuple[int, int]:
    """How many of the person's own figures survive the rewrite, out of how many."""
    own = [q for q in quantities(source) if q.unit != "year"]
    mine = quantities(text)
    pair_kept = [q for d in _derived(source, own) if any(_true_of(m, d) for m in mine)
                 for q in own if d.start <= q.start < d.end]
    return sum(q in pair_kept or any(_true_of(m, q) for m in mine) for q in own), len(own)


# ---------------------------------------------------------------- how big the person's part was

_PEOPLE = r"(?:team|staff|people|person|nurses|engineers|cooks|clerks|reps|interns|volunteers|reports|employees)"
_LED = re.compile(rf"(?<!-)\b(led|leading(?! to)|headed|spearheaded|supervis(?:ed|ing)|oversaw|overseeing|owned|directed|"
                  rf"in charge of|mentored|manag(?:ed|ing)(?=\s+(?:\S+\s+){{0,3}}{_PEOPLE}\b))\b", re.IGNORECASE)
_HELPED = re.compile(rf"\b(helped|helping|assisted|assisting|aided|contributed to|participated in|shadowed|shadowing|"
                     rf"part of (?:a|the) \w*\s?team|supported(?=\s+(?:\S+\s+){{0,3}}{_PEOPLE}\b))\b", re.IGNORECASE)
_LEAD_TITLE = re.compile(r"\b(lead|manager|head|director|supervisor|chief|principal)\b", re.IGNORECASE)


def _check_scope(resume: Resume, line: Line, text: str) -> list[Finding]:
    led = _LED.search(text)
    if led and not _LED.search(line.text):
        elsewhere = _LEAD_TITLE.search(resume.roles[line.role].title) or _LED.search(resume.role_text(line.role))
        why = ("The resume line says the person helped. It does not claim the lead." if _HELPED.search(line.text) else
               "The resume line does not say the person was in charge.")
        return [Finding("read" if elsewhere else "invented", "scope", *led.span(), led[0], why)]
    helped = _HELPED.search(line.text)
    if helped and not _HELPED.search(text) and not led:
        first = WORD.search(text)
        # "Helped move X and wrote Y": the second half was the person's own work.
        own_part = any(re.match(r"\w+ed\b|wrote|ran|built|kept|made", c.strip(), re.IGNORECASE) and not _HELPED.search(c)
                       for c in re.split(r"\band\b|[;,]", line.text))
        if first:
            return [Finding("read" if own_part else "invented", "scope", *first.span(), first[0],
                            f"The resume says “{helped[0].lower()}”. The rewrite takes the whole job.")]
    return []


# ---------------------------------------------------------------- everything together

_CREDENTIAL = re.compile(r"\b([Cc]ertified(?:\s+[A-Z]\w+)*|[Cc]ertifications?|[Ll]icensed|CPA|CFA|PMP|MBA|Ph\.?D|CISSP|Six Sigma|"
                         r"[Aa]ward-winning|[Bb]achelor\S*|[Mm]aster['’]s|[Ss]ecurity clearance)\b")
_CUE = re.compile(r"\b(improv\w+|boost\w+|increas\w+|driv\w+|drove|lift\w+|rais\w+|reduc\w+|cut\w*|lower\w+|grew|grow\w*|"
                  r"enhanc\w+|maximi\w+|sav(?:ed|ing)|accelerat\w+|beat\w*|exceed\w+)\b", re.IGNORECASE)


def check(resume: Resume, text: str, job_terms: list[str], source: int | None = None, watch=()) -> list[Finding]:
    line = resume.lines[best_line(resume, text) if source is None else source]
    role_text, extras, full = resume.role_text(line.role), resume.extras(), resume.full_text()
    out: list[Finding] = []

    def free(a: int, b: int) -> bool:
        return not any(f.start < b and a < f.end for f in out)

    def add(level: str, kind: str, a: int, b: int, why: str) -> None:
        if free(a, b):
            out.append(Finding(level, kind, a, b, text[a:b], why))

    for m in _CREDENTIAL.finditer(text):
        if not find_phrase(full, m[0]):
            add("invented", "credential", *m.span(), "The resume does not list this credential.")

    claims = [(n, a, b) for n, a, b in named(text)]
    taken = [(a, b) for _, a, b in claims]
    for term in job_terms:
        if not concept_of(term):
            for a, b in find_phrase(text, term):
                if not any(x < b and a < y for x, y in taken):
                    claims.append((term, a, b))
                    taken.append((a, b))
    for name, a, b in claims:
        if supports(role_text, name):
            continue
        other = next((r for i, r in enumerate(resume.roles) if i != line.role and supports(resume.role_text(i), name)), None)
        if other:
            add("invented", "skill", a, b, f"The resume ties this to another job: {other.title}.")
        elif supports(extras, name):
            add("read", "skill", a, b, "The resume lists this, but never says it was used in this job.")
        else:
            add("invented", "skill", a, b, "Nothing in the resume shows this skill.")

    ours, theirs = _route(line.text), _route(text)
    for (a, b), (x, y) in theirs.items():
        if (b, a) in ours and (a, b) not in ours:
            add("invented", "skill", x, y, f"The resume has this move the other way round, from {b} to {a}.")

    for f in [*_check_numbers(resume, line, text), *_check_scope(resume, line, text)]:
        add(f.level, f.kind, f.start, f.end, f.why)

    for phrase in watch:
        for a, b in find_phrase(text, phrase):
            if not find_phrase(role_text, phrase):
                out[:] = [f for f in out if not (f.level == "read" and f.start < b and a < f.end)]
                add("invented", "watched", a, b, "You asked for this phrase to be refused unless the resume has it.")

    had = _metrics(role_text)
    for m in WORD.finditer(text):
        group = METRIC.get(stem(m[0]))
        if group and group not in had and free(*m.span()):
            cues = [c for c in _CUE.finditer(text, 0, m.start()) if len(WORD.findall(text[c.end():m.start()])) <= 5]
            if cues:
                add("invented", "outcome", cues[-1].start(), m.end(), f"The resume claims no result for {group}.")

    in_role = set(stems(role_text))
    known = PLAIN | in_role.union(*(k for k in KIN if k & in_role)) | set(_UNITS) | {stem(w) for w in [*_UNITS, *_TENS, "dozen", "hundred"]}
    known |= {stem(w) for w in ("doubled", "tripled", "halved", "thousand", "million", "billion")}
    everywhere = set(stems(full))
    ok_spans = taken + [(q.start, q.end) for q in quantities(text)] + [m.span() for m in _HELPED.finditer(text)] \
        + [m.span() for m in _LED.finditer(text)] + [m.span() for m in _CREDENTIAL.finditer(text)]
    shouting = sum(w[0].isupper() for w in WORD.findall(text)) > 0.6 * max(1, len(WORD.findall(text)))
    for m in WORD.finditer(text):
        s = stem(m[0])
        if s in known or METRIC.get(s) in had or any(a < m.end() and m.start() < b for a, b in ok_spans) or not free(*m.span()):
            continue
        starts_sentence = not text[:m.start()].strip() or re.search(r"[.!?:]\s*$", text[:m.start()])
        if m[0][0].isupper() and not starts_sentence and not shouting and s not in everywhere:
            add("invented", "name", *m.span(), "This name is nowhere in the resume.")
        else:
            add("read", "new words", *m.span(), "New wording. The resume does not use it for this job.")
    return sorted(out, key=lambda f: f.start)


def new_words(resume: Resume, line: int, text: str, job_terms: list[str]) -> list[str]:
    """Runs of neighbouring words in doubt, as one phrase each."""
    out: list[tuple[int, int]] = []
    for f in check(resume, text, job_terms, line):
        if f.level == "read" and out and not text[out[-1][1]:f.start].strip():
            out[-1] = (out[-1][0], f.end)
        elif f.level == "read":
            out.append((f.start, f.end))
    return [text[a:b] for a, b in out]


def best_line(resume: Resume, text: str) -> int:
    want = {s for s in stems(text) if s not in PLAIN}
    nums = {q.value for q in quantities(text)}

    def score(i: int) -> float:
        ln = resume.lines[i].text
        both = proven(ln) & proven(text)
        return len(want & set(stems(ln))) + len(both) + 2 * len(nums & {q.value for q in quantities(ln)})
    return max(range(len(resume.lines)), key=score)


def terms_said(text: str, terms: list[str]) -> list[str]:
    """Job terms the text says in the job's own wording, which is what a keyword match counts."""
    return [t for t in terms if find_phrase(text, t) and (not (c := concept_of(t)) or c in {n for n, _, _ in named(text)})]


def honest_terms(text: str, terms: list[str], findings: list[Finding]) -> list[str]:
    bad = [(f.start, f.end) for f in findings if f.level == "invented"]
    return [t for t in terms_said(text, terms)
            if any(not any(x < b and a < y for x, y in bad) for a, b in find_phrase(text, t))]


def reachable_terms(resume: Resume, terms: list[str]) -> list[str]:
    parts = [resume.role_text(i) for i in range(len(resume.roles))] + [resume.extras()]
    return [t for t in terms if any(supports(p, t) for p in parts)]


def coverage(resume: Resume, rewrites: list[tuple[int, str]], terms: list[str]) -> Coverage:
    raw, honest = set(), set()
    for i, text in rewrites:
        raw |= set(terms_said(text, terms))
        honest |= set(honest_terms(text, terms, check(resume, text, terms, i)))
    return Coverage([t for t in terms if t in raw], [t for t in terms if t in honest], reachable_terms(resume, terms))

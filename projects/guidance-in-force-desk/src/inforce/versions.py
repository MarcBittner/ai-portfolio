"""Which wording of a section governs one case. Dates are inclusive at both ends."""
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

PROGRAMS = ("Vouchers", "Public housing", "Project-based")


@dataclass(frozen=True)
class Version:
    section: str
    title: str
    source: str
    issued: date
    start: date
    until: date | None
    applies_by: str  # "action" or "application": the date of the case that decides
    programs: tuple[str, ...]
    text: str  # empty when the notice rescinds the section

    @classmethod
    def of(cls, section, title, source, issued, start, text, until=None, by="action", programs=PROGRAMS):
        return cls(section, title, source, date.fromisoformat(issued), date.fromisoformat(start),
                   date.fromisoformat(until) if until else None, by, tuple(programs), text)

    @property
    def id(self) -> str:
        return f"{self.section} | {self.source}"


@dataclass
class Resolution:
    outcome: str  # in force, rescinded, conflict, needs application date, none
    version: Version | None = None
    rivals: list[Version] = field(default_factory=list)
    trail: list[dict] = field(default_factory=list)


def _state(v: Version, program: str, action: date, application: date) -> str:
    if program not in v.programs:
        return "Other program"
    day = action if v.applies_by == "action" else application
    if day < v.start:
        return "Not yet"
    return "Expired" if v.until and day > v.until else "applies"


def _pick(versions: list[Version], program: str, action: date, application: date) -> tuple[str, list[Version]]:
    live = [v for v in versions if _state(v, program, action, application) == "applies"]
    if not live:
        return "none", []
    by_start = max(live, key=lambda v: (v.start, v.issued))
    rivals = [v for v in live if v is not by_start and v.text != by_start.text
              and (v.issued > by_start.issued or (v.issued, v.start) == (by_start.issued, by_start.start))]
    if rivals:
        return "conflict", [by_start, *rivals]
    return ("in force" if by_start.text else "rescinded"), [by_start]


def resolve(versions: list[Version], program: str, action: date, application: date | None) -> Resolution:
    """The latest start date governs. If another live notice was issued later but starts earlier, the order
    is unclear and a person decides."""
    if application is None:
        # Try every application date that could change the outcome. Nobody applies after the action.
        edges = {action}
        for v in versions:
            if v.applies_by == "application" and program in v.programs:
                edges |= {v.start - timedelta(days=1), v.start} | ({v.until + timedelta(days=1)} if v.until else set())
        tried = {d: _pick(versions, program, action, d) for d in edges if d <= action}
        if len({(outcome, tuple(v.id for v in won)) for outcome, won in tried.values()}) > 1:
            return Resolution("needs application date", rivals=sorted(
                {v for _, won in tried.values() for v in won}, key=lambda v: v.start, reverse=True))
        application = action
    outcome, won = _pick(versions, program, action, application)
    trail = []
    for v in sorted(versions, key=lambda v: (v.start, v.issued), reverse=True):
        state = _state(v, program, action, application)
        if state == "applies":
            state = "Replaced" if v not in won else {"in force": "In force", "conflict": "Order unclear"}.get(outcome, "Rescinds")
        trail.append({"source": v.source, "start": v.start.isoformat(), "until": v.until.isoformat() if v.until else None,
                      "applies_by": v.applies_by, "state": state, "text": v.text})
    return Resolution(outcome, won[0] if outcome in ("in force", "rescinded") else None,
                      won if outcome == "conflict" else [], trail)


class NoticeError(ValueError):
    pass


def _date(raw: str, n: int) -> date:
    try:
        day = date.fromisoformat(raw.strip())
        if not 1900 <= day.year <= 2200:
            raise ValueError
        return day
    except ValueError:
        raise NoticeError(f"Line {n}: {raw.strip()[:40]} is not a date. Write it as 2027-01-31.") from None


def parse_notice(text: str, titles: dict[str, str]) -> list[Version]:
    lines = [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if line.strip()]
    if not lines or not (m := re.fullmatch(r"NOTICE (\d{4}-\d{2,3})", lines[0][1], re.I)):
        raise NoticeError("At line 1: start with NOTICE and its number, for example NOTICE 2027-01.")
    source = f"Notice {m[1]}"
    if len(lines) < 2 or not (m := re.fullmatch(r"Issued:\s*(.+)", lines[1][1], re.I)):
        raise NoticeError("At line 2: write Issued: and a date.")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", m[1]):
        raise NoticeError(f"At line {lines[1][0]}: write Issued: and a date like 2026-12-15.")
    issued = _date(m[1], lines[1][0])
    items: list[dict] = []
    for n, line in lines[2:]:
        head = re.fullmatch(r"(Amends|Rescinds|Adds) section (\d+(?:\.\d+)*)\s*(.*)", line, re.I)
        if head:
            verb, section, title = head[1].lower(), head[2], head[3].strip()
            if verb == "adds" and section in titles:
                raise NoticeError(f"Line {n}: section {section} is already in the library. Use Amends.")
            if verb == "adds" and not title:
                raise NoticeError(f"Line {n}: a new section needs a title after its number.")
            if verb != "adds" and section not in titles:
                raise NoticeError(f"Line {n}: section {section} is not in the library. Use Adds for a new one.")
            if any(i["section"] == section for i in items):
                raise NoticeError(f"Line {n}: section {section} appears twice in this notice.")
            items.append({"n": n, "verb": verb, "section": section, "title": titles.get(section, title), "text": None,
                          "start": None, "until": None, "by": "", "programs": None, "seen": set()})
            continue
        if not items:
            raise NoticeError(f"Line {n}: expected Amends, Rescinds or Adds section and a number.")
        item = items[-1]
        key, colon, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key in ("programs", "applies to", "until", "text") and colon and key in item["seen"]:
            raise NoticeError(f"Line {n}: {key.capitalize()} appears twice for section {item['section']}.")
        item["seen"].add(key)
        if item["text"] is not None:
            if key in ("programs", "applies to", "until") and colon:
                raise NoticeError(f"Line {n}: put {key.capitalize()} before the Text line.")
            item["text"] += " " + line
        elif key == "programs":
            known = {p.lower(): p for p in PROGRAMS}
            names = [x.strip() for x in value.split(",") if x.strip()]
            bad = [x for x in names if x.lower() not in {*known, "all"}]
            if bad or not names:
                raise NoticeError(f"Line {n}: {', '.join(bad) or 'nothing'} is not a program. "
                                  f"Use all, or {', '.join(PROGRAMS)}.")
            item["programs"] = PROGRAMS if "all" in [x.lower() for x in names] else tuple(
                p for p in PROGRAMS if p.lower() in [x.lower() for x in names])
        elif key == "applies to":
            m = re.fullmatch(r"(actions effective|applications received) on or after (\d{4}-\d\d-\d\d)", value, re.I)
            if not m:
                raise NoticeError(f"At line {n}: write 'actions effective on or after' or 'applications received on or "
                                  "after' and a date.")
            item["by"] = "action" if m[1].lower() == "actions effective" else "application"
            item["start"] = _date(m[2], n)
        elif key == "until":
            item["until"] = _date(value, n)
        elif key == "text" and item["verb"] != "rescinds":
            item["text"] = value
        else:
            raise NoticeError(f"Line {n}: '{line[:40]}' is not a field of this notice.")
    if not items:
        raise NoticeError("The notice changes no section.")
    out = []
    for i in items:
        where = f"Section {i['section']} (line {i['n']})"
        if not i["start"]:
            raise NoticeError(f"{where} has no Applies to line.")
        if i["programs"] is None:
            raise NoticeError(f"{where} has no Programs line.")
        if i["verb"] != "rescinds" and not (i["text"] or "").strip():
            raise NoticeError(f"{where} has no Text.")
        if i["until"] and i["until"] < i["start"]:
            raise NoticeError(f"{where} ends before it starts.")
        out.append(Version(i["section"], i["title"], source, issued, i["start"], i["until"], i["by"], i["programs"],
                           (i["text"] or "").strip()))
    return out

"""Reads the six tables, the contract terms and the manager's rulings into one checked case."""
import csv
import io
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

EPOCH = datetime(2000, 1, 1)
DAY = 1440
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

COLUMNS = {
    "posts": ["post", "name", "site", "critical", "headcount", "days", "start", "end", "rate", "requires"],
    "credentials": ["officer", "credential", "valid_from", "valid_to", "reference"],
    "records": ["officer", "post", "clock_in", "clock_out", "source"],
    "approvals": ["ref", "post", "from", "to", "extra_officers", "overtime"],
    "outages": ["site", "from", "to", "reference"],
    "invoice": ["line", "officer", "post", "start", "end", "hours", "type", "rate", "amount"],
}
ROW_LIMIT = {"posts": 200, "credentials": 2000, "records": 4000, "approvals": 200, "outages": 100, "invoice": 1000}


class CaseError(Exception):
    def __init__(self, problems: list[dict]):
        self.problems = problems
        super().__init__("; ".join(f"{p['table']} row {p['row']}: {p['message']}" for p in problems))


@dataclass
class Post:
    code: str
    name: str
    site: str
    critical: bool
    rate: int
    requires: list[str]
    windows: list[tuple[int, int, int]] = field(default_factory=list)


@dataclass
class Line:
    id: str
    officer: str
    post: str
    start: int
    end: int
    minutes: int
    type: str
    rate: int
    amount: int
    order: int


@dataclass
class Case:
    posts: dict[str, Post]
    credentials: list[tuple[str, str, int, int, str]]
    records: list[tuple[str, str, int, int | None, str]]
    approvals: list[tuple[str, str, int, int, int, bool]]
    outages: list[tuple[str, int, int, str]]
    lines: list[Line]
    terms: dict
    rulings: list[dict]


def minute(d: datetime) -> int:
    return int((d - EPOCH).total_seconds() // 60)


def stamp(m: int) -> str:
    return (EPOCH + timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M")


def parse_time(text: str) -> int:
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%m/%d/%Y %H:%M",
              "%m/%d/%Y %I:%M %p"):
        try:
            d = datetime.strptime(text.strip(), f)
        except ValueError:
            continue
        if 2000 <= d.year <= 2100:
            return minute(d)
    raise ValueError(f"'{text}' is not a time like 2026-12-07 22:00")


def parse_date(text: str) -> date:
    for f in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            d = datetime.strptime(text.strip(), f).date()
        except ValueError:
            continue
        if 2000 <= d.year <= 2100:
            return d
    raise ValueError(f"'{text}' is not a date like 2026-12-07")


def day_start(d: date) -> int:
    return minute(datetime(d.year, d.month, d.day))


def number(text: str, name: str, top: float = 1_000_000) -> Decimal:
    try:
        v = Decimal(str(text).replace("$", "").replace(",", "").strip())
    except InvalidOperation:
        v = Decimal("NaN")
    if not v.is_finite() or v < 0 or v > Decimal(str(top)):
        raise ValueError(f"{name} '{text}' is not a number from 0 to {top:,.0f}")
    return v


def cents(text: str, name: str) -> int:
    v = number(text, name) * 100
    if v != v.to_integral_value():
        raise ValueError(f"{name} '{text}' has more than two decimals")
    return int(v)


def whole(text: str, name: str, top: int) -> int:
    v = number(text, name, top)
    if v != v.to_integral_value():
        raise ValueError(f"{name} '{text}' is not a whole number")
    return int(v)


def yes(text: str, name: str) -> bool:
    t = text.strip().lower()
    if t in ("yes", "y", "true", "1"):
        return True
    if t in ("no", "n", "false", "0", ""):
        return False
    raise ValueError(f"{name} '{text}' must be yes or no")


def clock(text: str) -> int:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", text.strip())
    if not m or int(m[2]) > 59 or int(m[1]) * 60 + int(m[2]) > DAY:
        raise ValueError(f"'{text}' is not a time of day like 22:00")
    return int(m[1]) * 60 + int(m[2])


def parse_days(text: str) -> list[int]:
    t = text.strip().lower()
    if t in ("daily", "every day", "all"):
        return list(range(7))
    out: list[int] = []
    for part in re.split(r"[ ;/]+", t):
        ends = [p[:3] for p in part.split("-")]
        if len(ends) > 2 or any(e not in DAYS for e in ends):
            raise ValueError(f"days '{text}' must look like daily, Mon-Fri or Sat Sun")
        a, b = DAYS.index(ends[0]), DAYS.index(ends[-1])
        out += [(a + i) % 7 for i in range((b - a) % 7 + 1)]
    return sorted(set(out))


def need(row: dict, *names: str) -> None:
    for n in names:
        if not row[n]:
            raise ValueError(f"{n} is empty")


def read_table(name: str, text: str) -> list[tuple[int, dict]]:
    def refuse(row: int, message: str):
        raise CaseError([{"table": name, "row": row, "message": message}])

    text = (text or "").lstrip("\ufeff")
    first = text.split("\n", 1)[0]
    sep = max(",;\t", key=first.count)
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=sep))
    except csv.Error as e:
        refuse(1, f"cannot be read as CSV ({e})")
    if not rows:
        refuse(1, "the table is empty; keep at least the heading row")
    head = [h.strip().lower().replace(" ", "_") for h in rows[0]]
    missing = [c for c in COLUMNS[name] if c not in head]
    if missing:
        refuse(1, f"missing column: {', '.join(missing)}")
    out = []
    for i, r in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in r):
            continue
        if len(r) > len(head):
            refuse(i, "more cells than headings; an amount with a comma needs quotes")
        cells = dict(zip(head, [c.strip() for c in r] + [""] * (len(head) - len(r)), strict=True))
        if any(len(c) > 200 for c in cells.values()):
            refuse(i, "a cell is longer than 200 characters")
        out.append((i, {c: cells[c] for c in COLUMNS[name]}))
    if len(out) > ROW_LIMIT[name]:
        refuse(1, f"{len(out)} rows; this page takes {ROW_LIMIT[name]}")
    return out


DEFAULT_TERMS = {
    "invoice_number": "", "invoice_total": "", "period_start": "", "period_days": 7, "received": "", "decide_days": 10,
    "grace": 7, "overtime": 1.5, "holiday": 1.5, "holidays": "", "credit_hour": 150, "credit_cap": 10,
    "fill_target": 98, "cure_minutes": 60, "budget": "",
}


def read_terms(raw: dict) -> dict:
    t = {k: str(raw.get(k, v) if raw.get(k) is not None else v).strip() for k, v in DEFAULT_TERMS.items()}
    problems, out = [], {"invoice_number": t["invoice_number"][:60]}

    def take(key, fn):
        try:
            out[key] = fn(t[key])
        except ValueError as e:
            problems.append({"table": "terms", "row": 0, "field": key, "message": f"{key.replace('_', ' ')}: {e}"})

    take("period_start", parse_time)
    take("received", parse_date)
    take("period_days", lambda v: max(1, whole(v, "days", 31)))
    take("decide_days", lambda v: whole(v, "days", 365))
    take("grace", lambda v: whole(v, "minutes", 60))
    take("overtime", lambda v: number(v, "factor", 10))
    take("holiday", lambda v: number(v, "factor", 10))
    take("holidays", lambda v: {day_start(parse_date(d)) for d in re.split(r"[ ,;]+", v) if d})
    take("credit_hour", lambda v: cents(v, "amount"))
    take("credit_cap", lambda v: number(v, "per cent", 100))
    take("fill_target", lambda v: number(v, "per cent", 100))
    take("cure_minutes", lambda v: whole(v, "minutes", 100_000))
    take("invoice_total", lambda v: cents(v, "amount") if v else None)
    take("budget", lambda v: cents(v, "amount") if v else None)
    if problems:
        raise CaseError(problems)
    return out


def read_case(raw: dict) -> Case:
    terms = read_terms(raw.get("terms") or {})
    tables = {k: read_table(k, (raw.get("tables") or {}).get(k, "")) for k in COLUMNS}
    problems: list[dict] = []
    case = Case({}, [], [], [], [], [], terms, [])

    def span(a: str, b: str) -> tuple[int, int]:
        s, e = parse_time(a), parse_time(b)
        if e <= s:
            raise ValueError(f"the end {b} must be after the start {a}")
        return s, e

    def post(r):
        need(r, "post", "name", "site", "days")
        req = [x for x in re.split(r"[ ;|]+", r["requires"].lower()) if x]
        p = Post(r["post"], r["name"], r["site"], yes(r["critical"], "critical"), cents(r["rate"], "rate"), req)
        known = case.posts.setdefault(p.code, p)
        if (known.name, known.site, known.critical, known.rate, known.requires) != (
                p.name, p.site, p.critical, p.rate, p.requires):
            raise ValueError(f"post {p.code} is listed before with another name, site, rate or requirement")
        a, b, n = clock(r["start"]), clock(r["end"]), whole(r["headcount"], "headcount", 50)
        length = b - a if b > a else b - a + DAY
        days = parse_days(r["days"])
        first = terms["period_start"] - terms["period_start"] % DAY
        for i in range(-1, terms["period_days"] + 1):
            d = first + i * DAY
            if (EPOCH + timedelta(minutes=d)).weekday() in days:
                s = max(d + a, terms["period_start"])
                e = min(d + a + length, terms["period_start"] + terms["period_days"] * DAY)
                if s < e:
                    known.windows.append((s, e, n))

    def credential(r):
        need(r, "officer", "credential")
        a, b = parse_date(r["valid_from"]), parse_date(r["valid_to"])
        if b < a:
            raise ValueError("valid_to is before valid_from")
        case.credentials.append((r["officer"], r["credential"].lower(), day_start(a), day_start(b) + DAY, r["reference"]))

    def record(r):
        need(r, "officer", "post")
        if not r["clock_in"]:
            raise ValueError("clock_in is empty")
        a, b = (span(r["clock_in"], r["clock_out"]) if r["clock_out"] else (parse_time(r["clock_in"]), None))
        case.records.append((r["officer"], r["post"], a, b, r["source"]))

    def approval(r):
        need(r, "ref", "post")
        a, b = span(r["from"], r["to"])
        case.approvals.append((r["ref"], r["post"], a, b, whole(r["extra_officers"] or "0", "extra_officers", 50),
                               yes(r["overtime"], "overtime")))

    def outage(r):
        need(r, "site")
        case.outages.append((r["site"], *span(r["from"], r["to"]), r["reference"]))

    seen: set[str] = set()

    def line(r):
        need(r, "line", "officer", "post")
        if r["line"] in seen:
            raise ValueError(f"line {r['line']} is on the invoice twice")
        seen.add(r["line"])
        a, b = span(r["start"], r["end"])
        if b - a > 2 * DAY:
            raise ValueError("a line longer than 48 hours must be split into shifts")
        kind = r["type"].upper()
        if kind not in ("REG", "OT", "HOL"):
            raise ValueError(f"type '{r['type']}' must be REG, OT or HOL")
        minutes = math.floor(number(r["hours"], "hours", 100) * 60 + Decimal("0.5"))
        case.lines.append(Line(r["line"], r["officer"], r["post"], a, b, minutes, kind, cents(r["rate"], "rate"),
                               cents(r["amount"], "amount"), len(case.lines)))

    readers = {"posts": post, "credentials": credential, "records": record, "approvals": approval, "outages": outage,
               "invoice": line}
    for name, fn in readers.items():
        for i, r in tables[name]:
            try:
                fn(r)
            except ValueError as e:
                problems.append({"table": name, "row": i, "message": str(e)})
    if not case.posts and not problems:
        problems.append({"table": "posts", "row": 1, "message": "add at least one post"})
    if not case.lines and not problems:
        problems.append({"table": "invoice", "row": 1, "message": "add at least one invoice line"})
    if problems:
        raise CaseError(problems[:25])
    case.rulings = read_rulings(raw.get("rulings") or [], {ln.id for ln in case.lines})
    return case


def read_rulings(raw: list, lines: set[str]) -> list[dict]:
    out = []
    for i, r in enumerate(raw[:2000], start=1):
        try:
            # A ruling on a line that a new invoice no longer has is dropped with the line.
            if str(r.get("line")) not in lines:
                continue
            item = {"kind": r.get("kind"), "line": str(r["line"]), "reference": str(r.get("reference", ""))[:80]}
            if item["kind"] == "proof":
                item["from"], item["to"] = parse_time(str(r.get("from"))), parse_time(str(r.get("to")))
                if item["to"] <= item["from"]:
                    raise ValueError("the proof must end after it starts")
            elif item["kind"] == "pay_anyway":
                item["reason"] = str(r.get("reason"))
            elif item["kind"] != "no_proof":
                raise ValueError(f"unknown ruling '{item['kind']}'")
            out.append(item)
        except (ValueError, AttributeError) as e:
            raise CaseError([{"table": "rulings", "row": i, "message": str(e)}]) from None
    return out

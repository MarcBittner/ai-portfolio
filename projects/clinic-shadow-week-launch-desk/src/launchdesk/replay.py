"""Replays a shadow week. The assistant's booking is worked out from the clinic's own rule sheet and compared with what
the schedulers did. A difference is a question for the clinic: is the sheet out of date, or was the booking wrong?"""
import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import cached_property
from itertools import combinations
from math import ceil, comb

from pydantic import BaseModel, Field

NURSE = "Nurse line"
OWNER = {"payers": ("Billing lead", 2), "nurse": ("Clinical lead", 3)}
MANAGER = ("Practice manager", 1)
RETEST_DAYS = 1
MOST_ROWS = 2000
MAX_QUESTIONS = 100


class DataError(ValueError):
    pass


@dataclass(frozen=True)
class Rule:
    clinic: str
    provider: str
    visit_type: str
    min_age: int
    max_age: int
    patients: str  # new, established or any
    payers: frozenset[str]  # empty means any


@dataclass(frozen=True)
class Call:
    id: str
    day: date
    clinic: str
    reason: str
    age: int
    patient: str
    payer: str
    note: str
    booked: str


@dataclass
class Week:
    rules: list[Rule]
    terms: dict[tuple[str, str], str]
    calls: list[Call]
    phrases: list[str]
    types: dict[str, list[str]] = field(default_factory=dict)

    @cached_property
    def rows(self) -> dict[tuple[str, str], list[Rule]]:
        out: dict[tuple[str, str], list[Rule]] = {}
        for r in self.rules:
            out.setdefault((r.clinic, r.visit_type), []).append(r)
        return out

    @cached_property
    def nurse_words(self) -> re.Pattern | None:
        return re.compile(rf"(?<!\w)(?:{'|'.join(re.escape(p.lower()) for p in self.phrases)})(?!\w)") if self.phrases else None


class Answer(BaseModel):
    who: str = Field(pattern="^(staff|sheet)$")
    value: str = Field(default="", max_length=200)
    sign_off: str = Field(default="", max_length=40)


class Limits(BaseModel):
    min_calls: int = Field(default=30, ge=1, le=5000)
    wrong_pct: float = Field(default=3, ge=0, le=100)
    staff_pct: float = Field(default=20, ge=0, le=100)


class Settings(BaseModel):
    today: date
    go_live: date
    holidays: list[date] = Field(default=[], max_length=60)
    limits: Limits = Limits()


def _rows(text: str, name: str, columns: list[str]) -> list[tuple[int, dict]]:
    reader = csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff")))
    head = [h.strip().lower() for h in reader.fieldnames or []]
    if not head:
        raise DataError(f"The {name.lower()} {'are' if name == 'Calls' else 'is'} empty.")
    if missing := [c for c in columns if c not in head]:
        raise DataError(f"{name}: the first line needs a column named {', '.join(missing)}.")
    reader.fieldnames = head
    out = []
    for r in reader:
        row = {c: (r.get(c) or "").strip() for c in columns}
        # A bar separates the parts of a question's id, so only the payers list may use it.
        if any("|" in v for c, v in row.items() if c not in ("payers", "note")):
            raise DataError(f"{name}, line {reader.line_num}: only payers may contain the | sign.")
        if len(out) >= MOST_ROWS:
            raise DataError(f"{name}: at most {MOST_ROWS:,} lines can be read.")
        out.append((reader.line_num, row))
    return out


def _age(raw: str, where: str) -> int:
    if not re.fullmatch(r"\d{1,3}", raw) or int(raw) > 120:
        raise DataError(f"{where}: {raw[:20] or 'an empty field'} is not an age from 0 to 120.")
    return int(raw)


def read_week(rules_csv: str, terms_csv: str, calls_csv: str, phrases: list[str]) -> Week:
    rules = []
    for n, r in _rows(rules_csv, "Rule sheet", ["clinic", "provider", "visit_type", "min_age", "max_age", "patients", "payers"]):
        where = f"Rule sheet, line {n}"
        low, high = _age(r["min_age"], where), _age(r["max_age"], where)
        if low > high:
            raise DataError(f"{where}: the lowest age is above the highest age.")
        if r["patients"].lower() not in ("new", "established", "any"):
            raise DataError(f"{where}: patients must be new, established or any.")
        if not (r["clinic"] and r["provider"] and r["visit_type"]):
            raise DataError(f"{where}: clinic, provider and visit_type are needed.")
        payers = frozenset(p.strip() for p in r["payers"].split("|") if p.strip() and p.strip().lower() != "any")
        rules.append(Rule(r["clinic"], r["provider"], r["visit_type"], low, high, r["patients"].lower(), payers))
    if not rules:
        raise DataError("The rule sheet is empty.")
    types: dict[str, list[str]] = {}
    for r in rules:
        if r.visit_type not in types.setdefault(r.clinic, []):
            types[r.clinic].append(r.visit_type)
    terms = {}
    for n, r in _rows(terms_csv, "Word list", ["clinic", "term", "visit_type"]):
        if r["visit_type"] not in types.get(r["clinic"], []):
            raise DataError(f"Word list, line {n}: {r['visit_type'][:40]} is not a visit type of {r['clinic'][:40]} in the rule sheet.")
        terms[r["clinic"], r["term"].lower()] = r["visit_type"]
    calls, seen = [], set()
    for n, r in _rows(calls_csv, "Calls", ["id", "day", "clinic", "reason", "age", "patient", "payer", "note", "booked"]):
        where = f"Calls, line {n}"
        try:
            day = date.fromisoformat(r["day"])
        except ValueError:
            raise DataError(f"{where}: {r['day'][:20] or 'an empty field'} is not a day like 2027-01-04.") from None
        if not r["id"] or r["id"] in seen:
            raise DataError(f"{where}: each call needs an id of its own.")
        if r["clinic"] not in types:
            raise DataError(f"{where}: {r['clinic'][:40]} is not in the rule sheet.")
        if r["patient"].lower() not in ("new", "established"):
            raise DataError(f"{where}: patient must be new or established.")
        if not r["booked"] or not r["reason"]:
            raise DataError(f"{where}: reason and booked are needed.")
        seen.add(r["id"])
        booked = NURSE if r["booked"].lower() == NURSE.lower() else r["booked"]
        calls.append(Call(r["id"], day, r["clinic"], r["reason"], _age(r["age"], where), r["patient"].lower(), r["payer"], r["note"], booked))
    if not calls:
        raise DataError("The calls are empty.")
    return Week(rules, terms, calls, [p.strip().lower() for p in phrases if p.strip()], types)


def _says(call: Call, phrases: str) -> bool:
    """One of the phrases, separated by commas, is in the note or the reason."""
    texts = call.note.lower(), call.reason.lower()
    return any(p in t and re.search(rf"(?<!\w){re.escape(p)}(?!\w)", t) for p in _split(phrases) for t in texts)


def _split(phrases: str) -> list[str]:
    return list(dict.fromkeys(p for p in (" ".join(x.lower().split()) for x in phrases.split(",")) if p))


def _payer(p: str) -> str:
    return p or "self-pay"


def _gaps(rule: Rule, call: Call) -> tuple[str, ...]:
    out = []
    if call.age < rule.min_age:
        out.append("min_age")
    if call.age > rule.max_age:
        out.append("max_age")
    if rule.patients not in ("any", call.patient):
        out.append("patients")
    if rule.payers and call.payer not in rule.payers:
        out.append("payers")
    return tuple(out)


def decide(week: Week, call: Call) -> set[str]:
    """Whom the assistant could book. Empty means it hands the call to staff."""
    if week.nurse_words and (week.nurse_words.search(call.note.lower()) or week.nurse_words.search(call.reason.lower())):
        return {NURSE}
    kind = week.terms.get((call.clinic, call.reason.lower()))
    return {r.provider for r in week.rows.get((call.clinic, kind), []) if not _gaps(r, call)}


def _question_id(week: Week, call: Call) -> str | None:
    """The one question whose answer settles this call."""
    if call.booked == NURSE:
        return f"nurse|{call.clinic}"
    kind = week.terms.get((call.clinic, call.reason.lower()))
    if not kind:
        return f"term|{call.clinic}|{call.reason.lower()}"
    rows = [_gaps(r, call) for r in week.rows.get((call.clinic, kind), []) if r.provider == call.booked]
    gaps = min(rows, key=len) if rows else ("visit_type",)
    return f"rule|{call.clinic}|{call.booked}|{kind}|{'+'.join(gaps)}"


def _join(xs) -> str:
    xs = list(xs)
    return xs[0] if len(xs) == 1 else f"{', '.join(xs[:-1])} and {xs[-1]}" if xs else ""


def _apply(week: Week, qid: str, answer: Answer, calls: list[Call]) -> tuple[Week, str]:
    kind, clinic, *rest = qid.split("|")
    if kind == "nurse":
        if answer.who != "staff":
            raise DataError("A call that staff sent to the nurse line cannot be waved through. Add a phrase.")
        phrases = _split(answer.value)
        if not phrases or min(map(len, phrases)) < 3:
            raise DataError("Choose or type the phrase that sends such a call to the nurse line.")
        if not answer.sign_off.strip():
            raise DataError("A nurse line phrase needs the clinical lead's sign-off. Type their initials.")
        names = _join(f'"{p}"' for p in phrases)
        note = f"All clinics: {names} {'goes' if len(phrases) == 1 else 'go'} to the nurse line, signed off by {answer.sign_off.strip()}"
        return replace(week, phrases=[*week.phrases, *phrases]), note
    if kind == "term":
        if answer.who == "sheet":
            return week, ""
        if answer.value not in week.types[clinic]:
            raise DataError(f'Choose a visit type for "{rest[0]}".')
        return replace(week, terms={**week.terms, (clinic, rest[0]): answer.value}), f'"{rest[0]}" now means {answer.value}'
    if answer.who == "sheet":
        return week, ""
    provider, visit, gaps = rest
    if gaps == "visit_type":
        ages, seen, payers = [c.age for c in calls], {c.patient for c in calls}, sorted({c.payer for c in calls})
        row = Rule(clinic, provider, visit, min(ages), max(ages), seen.pop() if len(seen) == 1 else "any", frozenset(payers))
        text = f"new row, ages {row.min_age} to {row.max_age}, {row.patients} patients, {_join(map(_payer, payers))}"
        return replace(week, rules=[*week.rules, row]), f"{provider}, {visit}: {text}"
    want, rules, notes = tuple(gaps.split("+")), list(week.rules), []
    for i, r in enumerate(week.rules):
        if (r.clinic, r.provider, r.visit_type) == (clinic, provider, visit):
            # A call that an earlier row now takes needs no second change.
            mine = [c for c in calls if _gaps(r, c) == want and not any(
                (x.clinic, x.provider, x.visit_type) == (clinic, provider, visit) and not _gaps(x, c) for x in rules)]
            if mine:
                rules[i], said = _widened(r, want, mine)
                notes += [n for n in said if n not in notes]
    return replace(week, rules=rules), f"{provider}, {visit}: {_join(notes)}"


def _widened(old: Rule, want: tuple[str, ...], calls: list[Call]) -> tuple[Rule, list[str]]:
    new, notes = old, []
    if "min_age" in want:
        new = replace(new, min_age=min(c.age for c in calls))
        notes.append(f"lowest age {old.min_age} becomes {new.min_age}")
    if "max_age" in want:
        new = replace(new, max_age=max(c.age for c in calls))
        notes.append(f"highest age {old.max_age} becomes {new.max_age}")
    if "patients" in want:
        new = replace(new, patients="any")
        notes.append(f"takes new and established patients, not only {old.patients}")
    if "payers" in want:
        more = {c.payer for c in calls}
        new = replace(new, payers=old.payers | more)
        notes.append(f"also takes {_join(map(_payer, sorted(more)))}")
    return new, notes


def _outcome(week: Week, call: Call, sheet_holds: set[str]) -> str:
    could = decide(week, call)
    if call.booked in could:
        return "Agrees"
    if call.booked == NURSE:
        return "Missed nurse line" if could else "Left to staff"
    if not could or could == {NURSE}:
        return "Left to staff"
    return "Staff corrected" if _question_id(week, call) in sheet_holds else "Wrong provider"


def _groups(week: Week, sheet_holds: set[str]) -> dict[str, list[Call]]:
    """Calls that differ, by the question that would settle them."""
    out: dict[str, list[Call]] = {}
    for c in week.calls:
        result = _outcome(week, c, sheet_holds)
        if result in ("Agrees", "Staff corrected") or decide(week, c) == {NURSE}:
            continue
        if result == "Left to staff" and c.booked == NURSE:
            continue
        out.setdefault(_question_id(week, c), []).append(c)
    return out


def _replayed(week: Week, answers: dict[str, Answer]) -> tuple[Week, set[str], dict[str, tuple[str, list[Call]]]]:
    """Applies the answers. Words go first, because they decide which row a call is measured against."""
    done: dict[str, tuple[str, list[Call]]] = {}
    holds: set[str] = set()
    for kind in ("term", "nurse", "rule"):
        waiting = [q for q in answers if q.split("|")[0] == kind]
        while waiting:
            groups = _groups(week, holds)
            qid = next((q for q in waiting if q in groups), None)
            if not qid:
                break
            waiting.remove(qid)
            a = answers[qid]
            week, note = _apply(week, qid, a, groups[qid])
            if a.who == "sheet":
                holds.add(qid)
            done[qid] = note, groups[qid]
    return week, holds, done


def _describe(qid: str, calls: list[Call], week: Week) -> dict:
    kind, clinic, *rest = qid.split("|")
    n = len(calls)
    owner, wait = OWNER["nurse"] if kind == "nurse" else OWNER["payers"] if kind == "rule" and "payers" in rest[-1] else MANAGER
    options: list[dict] = []
    if kind == "nurse":
        text = (f"Staff sent {n} call{'s' * (n > 1)} to the nurse line. The assistant would have booked {'them' if n > 1 else 'it'}. "
                "Which words in the call should send it to the nurse?")
        options = _phrases(week, calls)
    elif kind == "term":
        text = f'Staff wrote "{rest[0]}" as the reason {n} time{"s" * (n > 1)}. It is not in the word list. Which visit is it?'
        for t in week.types[clinic]:
            trial = replace(week, terms={**week.terms, (clinic, rest[0]): t})
            options.append({"value": t, "explains": sum(c.booked in decide(trial, c) for c in calls), "extra": 0})
        options.sort(key=lambda o: -o["explains"])
    else:
        provider, visit, gaps = rest
        row = next((r for r in week.rules if (r.clinic, r.provider, r.visit_type) == (clinic, provider, visit)
                    and any("+".join(_gaps(r, c)) == gaps for c in calls)), None)
        ages = sorted(c.age for c in calls)
        span = f"aged {ages[0]}" if ages[0] == ages[-1] else f"aged {ages[0]} to {ages[-1]}"
        parts = []
        for g in gaps.split("+"):
            if g == "visit_type":
                parts.append(f"The sheet has no row for {provider} and {visit}")
            elif g == "min_age":
                parts.append(f"The sheet says {provider} sees ages {row.min_age} and up for {visit}")
            elif g == "max_age":
                parts.append(f"The sheet says {provider} sees ages up to {row.max_age} for {visit}")
            elif g == "patients":
                parts.append(f"The sheet says {provider} takes only {row.patients} patients for {visit}")
            else:
                parts.append(f"The sheet does not list {_join(sorted({_payer(c.payer) for c in calls}))} for {provider} and {visit}")
        who = f"{n} {'new ' if gaps == 'patients' and row.patients == 'established' else ''}patient{'s' * (n > 1)} {span}"
        text = f"{'. '.join(parts)}. Staff booked {who} there."
    return {"id": qid, "kind": kind, "text": text, "owner": owner, "wait": wait, "calls": [c.id for c in calls], "options": options}


def _phrases(week: Week, missed: list[Call]) -> list[dict]:
    """Two or three words from the notes, with the ordinary calls in every clinic that they would also stop."""
    dull = set("a an and the since for with has had is was on in of to at my her his after this last today morning night noon day days".split())
    found: Counter = Counter()
    for c in missed:
        for text in (c.note, c.reason):
            w = re.findall(r"[a-z']+", text.lower())
            found.update({" ".join(w[i:i + n]) for n in (2, 3) for i in range(len(w) - n + 1) if not {w[i], w[i + n - 1]} & dull})

    # Most missed calls that carry the phrase, then the shortest. Only the best 200 are tried.
    likely = sorted(found, key=lambda p: (-found[p], len(p), p))[:200]
    hits = {p: {i for i, c in enumerate(missed) if _says(c, p)} for p in likely}
    ordinary = [c for c in week.calls if c.booked != NURSE and decide(week, c) != {NURSE}]

    def option(p: str, caught: set[int]) -> dict:
        return {"value": p, "explains": len(caught), "extra": sum(_says(c, p) for c in ordinary)}

    out = sorted((option(p, hits[p]) for p in likely), key=lambda o: (-o["explains"], o["extra"], len(o["value"]), o["value"]))
    if out and out[0]["explains"] < len(missed):
        # No single phrase catches them all: add the phrase that catches most of the rest, again and again.
        chosen, caught = "", set()
        while best := max((p for p in likely if hits[p] - caught), key=lambda p: len(hits[p] - caught), default=None):
            longer = f"{chosen}, {best}" if chosen else best
            if len(longer) > 200:
                break
            chosen, caught = longer, caught | hits[best]
        if "," in chosen:
            out.insert(0, option(chosen, caught))
    return out[:4]


def upper_bound(wrong: int, n: int) -> float:
    """The highest true share that would still give this few wrong calls once in 20 weeks (one-sided, exact)."""
    if wrong >= n:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(50):
        p = (low + high) / 2
        if sum(comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(wrong + 1)) > 0.05:
            low = p
        else:
            high = p
    return high


class Calendar:
    def __init__(self, holidays: list[date]):
        self.off = set(holidays)

    def works(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self.off

    def move(self, d: date, days: int) -> date:
        step = timedelta(days=1 if days >= 0 else -1)
        for _ in range(abs(days)):
            d += step
            while not self.works(d):
                d += step
        return d

    def due(self, go_live: date) -> date:
        """Last day for an answer: the day before go-live is frozen, and the retest needs its own day."""
        return self.move(go_live, -1 - RETEST_DAYS)

    def first(self, go_live: date, ready: date) -> date:
        """The planned day, or the same weekday in a later week, moved past a holiday."""
        for week in range(60):
            d = go_live + timedelta(days=7 * week)
            while not self.works(d):
                d += timedelta(days=1)
            if self.due(d) >= ready:
                return d
        return d


def _measure(week: Week, holds: set[str], clinic: str, limits: Limits) -> dict:
    calls = [c for c in week.calls if c.clinic == clinic]
    out = Counter(_outcome(week, c, holds) for c in calls)
    booked, wrong, missed, staff = len(calls) - out["Left to staff"], out["Wrong provider"], out["Missed nurse line"], out["Left to staff"]
    failed = [k for k, bad in (("nurse", missed > 0), ("wrong", wrong * 100 > limits.wrong_pct * booked),
                               ("staff", staff * 100 > limits.staff_pct * len(calls)), ("calls", len(calls) < limits.min_calls)) if bad]
    return {"total": len(calls), "booked": booked, "wrong": wrong, "missed": missed, "to_staff": staff, "failed": failed,
            "agrees": out["Agrees"], "corrected": out["Staff corrected"]}


def _needed(week: Week, holds: set[str], clinic: str, open_questions: list[dict], limits: Limits) -> list[str] | None:
    """The fewest open questions whose answers bring the clinic inside its limits, if the clinic answers as its staff booked."""
    inside = lambda w, h: set(_measure(w, h, clinic, limits)["failed"]) <= {"calls"}  # noqa: E731
    if inside(week, holds):
        return []
    week = replace(week, calls=[c for c in week.calls if c.clinic == clinic], rules=[r for r in week.rules if r.clinic == clinic])
    best = {q["id"]: Answer(who="staff", value=q["options"][0]["value"] if q["options"] else "", sign_off="x") for q in open_questions}
    # A nurse line call without a note gives no phrase to try, so its question has no answer the app can test.
    open_questions = [q for q in open_questions if q["options"] or q["kind"] == "rule"]
    # Every set of the six biggest questions, fewest first. If none is enough, the rest are added one by one, biggest first.
    front = open_questions[:6]
    sets = [s for n in range(1, len(front) + 1) for s in sorted(
        combinations(front, n), key=lambda s: (max(q["wait"] for q in s), -sum(len(q["calls"]) for q in s)))]
    for s in sets:
        after, _, _ = _replayed(week, {q["id"]: best[q["id"]] for q in s})
        if inside(after, holds):
            return [q["id"] for q in s]
    if len(open_questions) > 6:
        after, _, _ = _replayed(week, {q["id"]: best[q["id"]] for q in front})
        for n, q in enumerate(open_questions[6:], 7):
            after, _, _ = _replayed(after, {q["id"]: best[q["id"]]})
            if inside(after, holds):
                return [x["id"] for x in open_questions[:n]]
    return None


def board(week: Week, answers: dict[str, Answer], settings: Settings) -> dict:
    after, holds, done = _replayed(week, answers)
    groups, cal, limits = _groups(after, holds), Calendar(settings.holidays), settings.limits
    if len(groups) > MAX_QUESTIONS:
        raise DataError(f"This week leaves {len(groups)} open questions. The desk takes {MAX_QUESTIONS}. "
                        "Add the common reasons to the word list and the missing rows to the rule sheet first.")
    clinics = []
    for clinic in week.types:
        calls = [c for c in week.calls if c.clinic == clinic]
        if not calls:
            continue
        m = _measure(after, holds, clinic, limits)
        questions = [_describe(q, cs, after) for q, cs in groups.items() if q.split("|")[1] == clinic and q not in holds]
        questions.sort(key=lambda q: (q["kind"] != "nurse", -len(q["calls"]), q["id"]))
        needed = _needed(after, holds, clinic, questions, limits)
        days = len({c.day for c in calls})
        more = max(0, ceil((limits.min_calls - len(calls)) / (len(calls) / days))) if "calls" in m["failed"] else 0
        wait = max([q["wait"] for q in questions if needed and q["id"] in needed], default=0)
        ready = cal.move(settings.today, max(wait, more))
        go_live = cal.first(settings.go_live, ready) if m["failed"] and needed is not None else settings.go_live
        clinics.append(m | {
            "clinic": clinic, "decision": "Hold" if m["failed"] else "Go", "questions": questions, "needed": needed, "more_days": more,
            "go_live": go_live.isoformat() if needed is not None else None, "answer_by": cal.due(go_live).isoformat(),
            "planned_due": cal.due(settings.go_live).isoformat(),
            "bound": round(100 * upper_bound(m["wrong"], m["booked"]), 1),
            "answered": [{"id": q, "who": answers[q].who, "note": note, "calls": len(cs)} for q, (note, cs) in done.items()
                         if q.split("|")[1] == clinic],
            "changes": [note for q, (note, _) in done.items() if note and q.split("|")[1] == clinic],
            "calls": [{"id": c.id, "day": c.day.isoformat(), "reason": c.reason, "age": c.age, "patient": c.patient, "payer": c.payer,
                       "note": c.note, "booked": c.booked, "assistant": sorted(decide(after, c)), "outcome": _outcome(after, c, holds)}
                      for c in calls]})
    return {"clinics": clinics, "unused": [q for q in answers if q not in done]}

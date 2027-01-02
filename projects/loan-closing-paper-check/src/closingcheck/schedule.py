"""The chain of reviews: when a deal closes, what holds it up, and what asking earlier changes."""

import heapq
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from statistics import median

from . import rules
from .assumptions import CLIENT_AT_ONCE
from .history import FINAL, PAPERS, STEPS, Deal, Event

SQL_FILE = Path(__file__).parent / "steps.sql"
CHOICES = {
    "A": "Each reviewer asks when they reach the paper",
    "B": "One request right away",
    "C": "One request right away, and a new check whenever a paper is replaced",
}
ROUND_LIMIT = 6


class DidNotSettle(Exception):
    pass


def whole(number):
    return int(number + 0.5)


@dataclass
class Question:
    paper: str
    asked_on: int
    arrives_on: int
    for_nothing: bool


@dataclass
class Replay:
    closed: int
    questions: list


def typical(past):
    """Middle reading, answer and second-look days of each paper in the record."""
    out = {}
    for paper, spec in PAPERS.items():
        events = [e for d in past for e in d.events if e.paper == paper and e.round == 1]
        answers = [e.answer for e in events if e.answer is not None]
        relooks = [e.relook for e in events if e.answer is not None]
        out[paper] = (whole(median(e.look for e in events)),
                      whole(median(answers)) if answers else whole(sum(spec[4]) / 2),
                      whole(median(relooks)) if relooks else 2)
    return out


def order(usual):
    """Papers by the days that wait behind them: those that hold the closing come first."""
    behind = {}
    for paper in reversed(PAPERS):
        after = [behind[p] for p, spec in PAPERS.items() if paper in spec[1]]
        behind[paper] = usual[paper][0] + max(after, default=0)
    rank = sorted(PAPERS, key=lambda p: -(behind[p] + usual[p][1]))
    return {paper: n for n, paper in enumerate(rank)}


def replay(deal, choice, start=0, without=None, rank=None):
    """The same papers, faults and answer times; only the day of asking differs."""
    first = {e.paper: e for e in deal.events if e.round == 1}
    rank = rank or {paper: n for n, paper in enumerate(PAPERS)}
    slots = [start] * CLIENT_AT_ONCE
    questions, arrives = [], {}

    def ask(paper, on, answer):
        if choice == "A":
            return on + answer
        begin = max(on, heapq.heappop(slots))
        heapq.heappush(slots, begin + answer)
        return begin + answer

    def skipped(event):
        return event.step == without

    if choice != "A":
        for paper in sorted(first, key=rank.get):
            e = first[paper]
            if skipped(e):
                continue
            if e.repaired_unasked_on is not None:
                arrives[paper] = e.repaired_unasked_on
                if arrives[paper] > start:
                    questions.append(Question(paper, start, arrives[paper], True))
            elif e.answer is not None:
                arrives[paper] = ask(paper, start, e.answer)
                questions.append(Question(paper, start, arrives[paper], False))

    done = {}
    for paper in PAPERS:
        if paper == FINAL or paper not in first:
            continue
        e = first[paper]
        ready = max([start, *(done[p] for p in e.depends_on if p in done)])
        if skipped(e):
            done[paper] = ready
            continue
        reach = ready + e.look
        arrive = arrives.get(paper)
        if choice == "A":
            if e.repaired_unasked_on is not None:
                arrive = e.repaired_unasked_on
                if arrive > reach:
                    questions.append(Question(paper, reach, arrive, True))
            elif e.answer is not None:
                arrive = ask(paper, reach, e.answer)
                questions.append(Question(paper, reach, arrive, False))
        done[paper] = reach if arrive is None else max(reach, arrive) + e.relook

    final = first[FINAL]
    final_ready = max([start, *done.values()])
    checked = final_ready if skipped(final) else final_ready + final.look
    closed = checked
    for e in sorted((e for e in deal.events if e.round == 2), key=lambda e: e.replaced_on):
        if skipped(e) or e.replaced_on > checked:
            continue
        seen = e.replaced_on if choice == "C" else max(e.replaced_on, final_ready)
        arrive = seen
        if e.answer is not None:
            arrive = ask(e.paper, seen, e.answer)
            questions.append(Question(e.paper, seen, arrive, False))
        closed = max(closed, max(arrive, done[e.paper]) + e.relook)
    return Replay(closed, questions)


@dataclass
class Summary:
    choice: str
    days: int
    for_nothing: int
    questions: int

    @property
    def needless(self):
        return self.for_nothing


def summary(past, choice):
    rank = order(typical(past))
    runs = [replay(d, choice, rank=rank) for d in past]
    return Summary(choice, whole(median(r.closed for r in runs)),
                   sum(q.for_nothing for r in runs for q in r.questions), sum(len(r.questions) for r in runs))


@dataclass
class Step:
    number: int
    name: str
    days: int
    saved: int


@dataclass
class Strip:
    steps: list
    longest: Step
    holding: Step


def database(past):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE events (deal INTEGER, paper TEXT, step INTEGER, round INTEGER, depends_on TEXT,"
               " ready_on INTEGER, asked_on INTEGER, answered_on INTEGER, reviewed_on INTEGER)")
    db.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?)",
                   [(e.deal, e.paper, e.step, e.round, " ".join(e.depends_on), e.ready_on, e.asked_on,
                     e.answered_on, e.reviewed_on) for d in past for e in d.events])
    return db


def strip(past):
    db = database(past)
    spent = dict(db.execute(SQL_FILE.read_text(encoding="utf-8")).fetchall())
    db.close()
    base = [replay(d, "A").closed for d in past]
    steps = []
    for number, name in enumerate(STEPS, 1):
        saved = median(b - replay(d, "A", without=number).closed for b, d in zip(base, past, strict=True))
        steps.append(Step(number, name, whole(spent[number]), whole(saved)))
    return Strip(steps, max(steps, key=lambda s: s.days), max(steps, key=lambda s: s.saved))


def current(faults, usual):
    """This folder as a deal: each paper takes the middle time of the record; the faults are the ones found."""
    events = []
    for paper, (step, needs, *_rest) in PAPERS.items():
        look, answer, relook = usual[paper]
        if paper in faults:
            events.append(Event(0, paper, step, 1, needs, 0, look, look + answer, look + answer + relook))
        else:
            events.append(Event(0, paper, step, 1, needs, 0, None, None, look))
    return Deal(0, events, 0)


@dataclass
class Outcome:
    result: object
    closing: date
    planned: date
    days: int
    rounds: int
    questions: dict
    rank: dict


def work_out(folder, readings, choice, past, today):
    """Which papers are at fault depends on the closing day, and the closing day on what is asked and when.
    Both are worked out together until the day stops moving."""
    term = {r.field: r.value for r in rules.verify(folder, readings)[0] if r.doc == "term-sheet"}
    signed, planned = date.fromisoformat(term["signed_on"]), date.fromisoformat(term["planned_closing"])
    usual = typical(past)
    rank = order(usual)
    closing = planned
    for round_number in range(1, ROUND_LIMIT + 1):
        result = rules.check(folder, readings, closing)
        faults = {i.paper for i in result.items}
        run = replay(current(faults, usual), choice, start=(today - signed).days, rank=rank)
        day = signed + timedelta(days=run.closed)
        if day == closing:
            result.items.sort(key=lambda i: rank[i.paper])
            return Outcome(result, closing, planned, run.closed, round_number,
                           {q.paper: q for q in run.questions}, rank)
        closing = day
    raise DidNotSettle(f"the closing day still moves after {ROUND_LIMIT} rounds")

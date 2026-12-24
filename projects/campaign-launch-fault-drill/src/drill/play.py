"""Play every order of faults against a workflow and keep the cheapest way to each broken promise.

A state is a plain tuple, so equal situations are met once however they were reached.
"""
import heapq
import time
from dataclasses import dataclass
from itertools import count
from typing import NamedTuple

from .spec import InputError, Spec

MAX_STATES = 150_000
MAX_SECONDS = 6.0


class State(NamedTuple):
    phase: str                                   # go, undo, done, undone
    at: int
    tries: int
    unanswered: bool                             # the step at hand was called and never answered
    answers: tuple[int, ...]                     # per step: which answer of the model the worker holds, 0 for none
    asked: tuple[int, ...]
    made: tuple[tuple[tuple[int, bool], ...], ...]  # per step: (answer used, does the worker know the id)
    closed: tuple[bool, ...]                     # per step: this launch's key was used, so nothing new is made
    over: tuple[bool, ...]                       # per step: more was released than was held
    late: tuple[tuple[int, int], ...]            # calls still on the way: (step, answer used)
    seen: bool                                   # a shopper could see it


class Failure(NamedTuple):
    rule: str
    step: str


@dataclass(frozen=True)
class Found:
    failure: Failure
    faults: int
    path: list[tuple[str, State, State]]


@dataclass(frozen=True)
class Played:
    found: list[Found]
    states: int
    whole: bool


def put(t: tuple, i: int, v) -> tuple:
    return (*t[:i], v, *t[i + 1:])


def start(spec: Spec) -> State:
    n = len(spec.steps)
    return State("go", 0, 0, False, (0,) * n, (0,) * n, ((),) * n, (False,) * n, (False,) * n, (), False)


def answer_of(spec: Spec, st: State, i: int) -> int:
    uses = spec.steps[i].uses
    return st.answers[spec.index(uses)] if uses else 0


def create(spec: Spec, st: State, i: int, answer: int, replied: bool) -> State:
    step, made = spec.steps[i], st.made[i]
    if st.closed[i]:
        if replied and made:
            made = tuple((a, True) for a, _ in made)
        return st._replace(made=put(st.made, i, made))
    if len(made) < 3:
        made = tuple(sorted((*made, (answer, replied))))
    return st._replace(made=put(st.made, i, made), closed=put(st.closed, i, step.idempotency_key), seen=st.seen or step.public)


def cancel(spec: Spec, st: State, i: int) -> State:
    step, made = spec.steps[i], st.made[i]
    if step.cancel_by == "key":
        # Remembering an early cancel only helps when the late create carries the same key.
        remembers = step.early_cancel == "remembered" and step.idempotency_key
        return st._replace(made=put(st.made, i, ()), closed=put(st.closed, i, st.closed[i] or remembers))
    if step.cancel_by == "id":
        return st._replace(made=put(st.made, i, tuple(m for m in made if not m[1])))
    return st._replace(made=put(st.made, i, made[:-1])) if made else st._replace(over=put(st.over, i, True))


def must_finish(spec: Spec, i: int, unanswered: bool) -> bool:
    """From the first call that shoppers may have seen, going back would break a promise."""
    live = next((n for n, s in enumerate(spec.steps) if s.public), None)
    return spec.after_live == "finish" and live is not None and (i > live or (i == live and unanswered))


def call_off(spec: Spec, st: State) -> State:
    i = st.at if st.unanswered and spec.unanswered_step == "cancel" else st.at - 1
    return back_to(st, i)


def back_to(st: State, i: int) -> State:
    return st._replace(phase="undo" if i >= 0 else "undone", at=max(i, 0), tries=0, unanswered=False, answers=(0,) * len(st.answers))


def no_answer(spec: Spec, st: State) -> State:
    st = st._replace(tries=min(st.tries + 1, spec.tries), unanswered=True)
    return call_off(spec, st) if st.tries >= spec.tries and not must_finish(spec, st.at, True) else st


def crash(spec: Spec, st: State) -> State:
    kept = tuple(a if s.save_answer else 0 for a, s in zip(st.answers, spec.steps, strict=True))
    return st._replace(answers=kept, unanswered=True)


def onward(spec: Spec, st: State) -> State:
    end = st.at + 1 == len(spec.steps)
    # Answers and counters stop mattering at the end. Clearing them joins equal situations.
    return st._replace(phase="done" if end else "go", at=0 if end else st.at + 1, tries=0, unanswered=False,
                       answers=(0,) * len(st.answers) if end else st.answers)


def moves(spec: Spec, st: State, may_fault: bool):
    """Yield (action, is it a fault, next state)."""
    for n, (i, a) in enumerate(st.late):
        yield f"late:{n}", False, create(spec, st, i, a, False)._replace(late=st.late[:n] + st.late[n + 1:])
    if st.phase == "go":
        yield from _forward(spec, st, may_fault)
    elif st.phase == "undo":
        step = spec.steps[st.at]
        if step.decision or not step.cancel or (step.cancel_by == "id" and not any(known for _, known in st.made[st.at])):
            yield "skip", False, back_to(st, st.at - 1)
            return
        gone = cancel(spec, st, st.at)
        yield "cancel", False, back_to(gone, st.at - 1)
        if may_fault:
            yield "cancel-lost-reply", True, gone


def _forward(spec: Spec, st: State, may_fault: bool):
    i, step = st.at, spec.steps[st.at]
    if step.decision:
        asked = min(st.asked[i] + 1, len(step.decision))
        told = st._replace(asked=put(st.asked, i, asked))
        yield "ok", False, onward(spec, told._replace(answers=put(st.answers, i, asked)))
        if may_fault:
            yield "lost-reply", True, no_answer(spec, told)
            yield "refused", True, call_off(spec, st)
        return
    if step.uses and not answer_of(spec, st, i):
        d = spec.index(step.uses)
        asked = min(st.asked[d] + 1, len(spec.steps[d].decision))
        yield "ask-again", False, st._replace(asked=put(st.asked, d, asked), answers=put(st.answers, d, asked))
        return
    a = answer_of(spec, st, i)
    yield "ok", False, onward(spec, create(spec, st, i, a, True))
    if may_fault:
        done = create(spec, st, i, a, False)
        yield "lost-reply", True, no_answer(spec, done)
        yield "lost-call", True, no_answer(spec, st)
        yield "slow-call", True, no_answer(spec, st._replace(late=tuple(sorted((*st.late, (i, a))))))
        yield "crash", True, crash(spec, done)
        if not must_finish(spec, i, st.unanswered):
            yield "refused", True, call_off(spec, st)


def broken(spec: Spec, st: State) -> list[Failure]:
    out = [Failure("over", spec.steps[i].id) for i, o in enumerate(st.over) if o]
    for i, s in enumerate(spec.steps):
        if st.made[i] and any(not st.made[spec.index(n)] for n in s.needs):
            out.append(Failure("bare", s.id))
    if st.late or st.phase not in ("done", "undone"):
        return out
    if st.phase == "undone":
        out += [Failure("left", s.id) for i, s in enumerate(spec.steps) if st.made[i]]
        return out + [Failure("seen", next(s.id for s in spec.steps if s.public))] if st.seen else out
    out += [Failure("twice", s.id) for i, s in enumerate(spec.steps) if len(st.made[i]) > 1]
    for d in {s.uses for s in spec.steps if s.uses}:
        if len({a for i, s in enumerate(spec.steps) if s.uses == d for a, _ in st.made[i]}) > 1:
            out.append(Failure("mismatch", d))
    return out


def play(spec: Spec, faults: int, until=None, deadline: float | None = None) -> Played:
    """Cheapest first: fewest faults, then fewest moves. `until` ends the search at the first failure it accepts.

    `deadline` is in processor seconds of this thread, so one visitor's work does not use up another's time.
    """
    deadline, tick = deadline or time.thread_time() + MAX_SECONDS, count()
    first = start(spec)
    came: dict[State, tuple[State, str] | None] = {}
    best: dict[Failure, Found] = {}
    heap = [(0, 0, next(tick), first, None)]
    while heap:
        used, depth, n, st, origin = heapq.heappop(heap)
        if st in came:
            continue
        came[st] = origin
        if len(came) > MAX_STATES or (n % 256 == 0 and time.thread_time() > deadline):
            raise InputError("This workflow has more fault orders than the demo plays. Allow fewer faults, or split it")
        for f in broken(spec, st):
            if f not in best:
                best[f] = Found(f, used, _path(came, st))
                if until and until(f):
                    return Played(list(best.values()), len(came), False)
        for action, fault, new in moves(spec, st, used < faults):
            if new not in came:
                heapq.heappush(heap, (used + fault, depth + 1, next(tick), new, (st, action)))
    return Played(list(best.values()), len(came), True)


def _path(came: dict, st: State) -> list[tuple[str, State, State]]:
    out = []
    while came[st]:
        before, action = came[st]
        out.append((action, before, st))
        st = before
    return out[::-1]


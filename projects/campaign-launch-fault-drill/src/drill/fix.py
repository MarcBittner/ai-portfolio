"""Find the contract changes that close a failure, and prove each one is needed."""
import time
from dataclasses import dataclass

from .play import Failure, Found, Played, play
from .spec import Edit, InputError, Spec, apply, edit, parse
from .words import worker

MAX_SECONDS = 15.0


@dataclass(frozen=True)
class Change:
    owner: str
    ours: bool             # the workflow can do it alone, no other team has to move
    ask: str
    edits: tuple[Edit, ...]


def options(spec: Spec) -> list[Change]:
    out: list[Change] = []
    own, one = worker(spec), spec.one
    moves = {}
    for i, s in enumerate(spec.steps):
        if later := [n for n in s.needs if spec.index(n) > i]:
            moves[s.id] = Edit(s.id, "after", max(later, key=spec.index))
    # A step that has to come first is before the live one only once the steps are moved.
    moved = edit(spec, list(moves.values()))
    live = next((i for i, s in enumerate(moved.steps) if s.public), len(moved.steps))
    if spec.unanswered_step == "skip":
        out.append(Change(own, True, f"When the {one} is called off, also cancel the step that never answered.", (Edit("", "unanswered_step", "cancel"),)))
    if spec.after_live == "undo" and live < len(spec.steps):
        out.append(Change(own, True, f"Once shoppers may have seen the {moved.steps[live].makes}, finish the {one}. Do not undo it.",
                          (Edit("", "after_live", "finish"),)))
    for s in spec.steps:
        if s.decision:
            if not s.save_answer:
                out.append(Change(own, True, f"Save the answer of {s.call} before the next call, so a restart does not ask the model again.",
                                  (Edit(s.id, "save_answer", "yes"),)))
            continue
        if s.id in moves:
            out.append(Change(own, True, f"Call {s.id} after {moves[s.id].value}.", (moves[s.id],)))
        if not s.idempotency_key:
            out.append(Change(s.team, False, f"Accept an idempotency key on {s.call}. A repeat with the same key makes nothing new.",
                              (Edit(s.id, "idempotency_key", "yes"),)))
        if not s.cancel:
            if moved.index(s.id) < live:
                out.append(Change(s.team, False, f"Add a cancel for the {s.makes} that takes the key of the {one}.",
                                  (Edit(s.id, "cancel", f"cancel {s.id} by key"), Edit(s.id, "cancel_by", "key"))))
        elif s.cancel_by != "key":
            now = "an id the worker may never get" if s.cancel_by == "id" else "an amount"
            out.append(Change(s.team, False, f"Let {s.cancel} take the key of the {one}, not {now}. A repeat changes nothing.",
                              (Edit(s.id, "cancel_by", "key"),)))
        if s.early_cancel == "ignored":
            out.append(Change(s.team, False, f"Remember a cancel that comes before its create. A late {s.call} with that key makes nothing.",
                              (Edit(s.id, "early_cancel", "remembered"),)))
    return out


def changed(text: str, changes: list[Change]) -> str:
    return apply(text, [e for c in changes for e in c.edits])


def _with(spec: Spec, changes: list[Change]) -> Spec:
    return edit(spec, [e for c in changes for e in c.edits])


def _bad(open_before: set[Failure], target: Failure | None):
    return lambda f: target is None or f == target or f not in open_before


def without(spec: Spec, changes: list[Change], c: Change, faults: int, target: Failure | None, deadline: float | None = None) -> tuple[Spec, Found]:
    """What still breaks when this one change is left out: the reason to ask for it."""
    known = {f.failure for f in play(spec, faults, deadline=deadline).found} if target else set()
    bad = _bad(known, target)
    left = _with(spec, [k for k in changes if k is not c])
    return left, next(f for f in play(left, faults, bad, deadline).found if bad(f.failure))


def solve(text: str, faults: int, target: Failure | None = None, deadline: float | None = None) -> tuple[list[Change], Played]:
    """One change if one is enough. Otherwise a set from which nothing can be left out."""
    spec, deadline = parse(text), deadline or time.thread_time() + MAX_SECONDS
    first = play(spec, faults, deadline=deadline)
    before = {f.failure for f in first.found}
    if not before or (target and target not in before):
        return [], first
    bad = _bad(before, target)

    def closes(changes: list[Change]) -> bool:
        return not any(bad(f.failure) for f in play(_with(spec, changes), faults, bad, deadline).found)

    every = options(spec)
    kept = next(([c] for c in every if target and closes([c])), None)
    if not kept:
        if not closes(every):
            return [], first
        kept = every
        # Try to do without other teams first: a change in our own worker costs nobody else a release.
        # Dropping one change can make another one needless, so go round until nothing more can go.
        smaller = True
        while smaller:
            smaller = False
            for c in sorted(kept, key=lambda c: c.ours):
                rest = [k for k in kept if k is not c]
                if closes(rest):
                    kept, smaller = rest, True
    if parse(changed(text, kept)) != _with(spec, kept):
        raise InputError("The changes cannot be written into this file. Write each setting on its own line")
    return kept, play(_with(spec, kept), faults, deadline=deadline)

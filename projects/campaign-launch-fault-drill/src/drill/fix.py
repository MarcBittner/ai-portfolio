"""Find the contract changes that close a failure, and prove each one is needed."""
import time
from dataclasses import dataclass

from .play import Failure, Found, Played, play
from .spec import Edit, Spec, apply, parse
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
    live = next((i for i, s in enumerate(spec.steps) if s.public), len(spec.steps))
    if spec.unanswered_step == "skip":
        out.append(Change(own, True, f"When the {one} is called off, also cancel the step that never answered.", (Edit("", "unanswered_step", "cancel"),)))
    if spec.after_live == "undo" and live < len(spec.steps):
        out.append(Change(own, True, f"Once shoppers may have seen the {spec.steps[live].makes}, finish the {one}. Do not undo it.",
                          (Edit("", "after_live", "finish"),)))
    for i, s in enumerate(spec.steps):
        if s.decision:
            if not s.save_answer:
                out.append(Change(own, True, f"Save the answer of {s.call} before the next call, so a restart does not ask the model again.",
                                  (Edit(s.id, "save_answer", "yes"),)))
            continue
        later = [n for n in s.needs if spec.index(n) > i]
        if later:
            last = max(later, key=spec.index)
            out.append(Change(own, True, f"Call {s.id} after {last}.", (Edit(s.id, "after", last),)))
        if not s.idempotency_key:
            out.append(Change(s.team, False, f"Accept an idempotency key on {s.call}. A repeat with the same key makes nothing new.",
                              (Edit(s.id, "idempotency_key", "yes"),)))
        if not s.cancel:
            if i < live:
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


def without(text: str, changes: list[Change], c: Change, faults: int, target: Failure | None) -> tuple[Spec, Found]:
    """What still breaks when this one change is left out: the reason to ask for it."""
    spec = parse(changed(text, [k for k in changes if k is not c]))
    known = {f.failure for f in play(parse(text), faults).found}
    found = play(spec, faults).found
    return spec, next(f for f in found if target is None or f.failure == target or f.failure not in known)


def _closes(text: str, changes: list[Change], faults: int, open_before: set[Failure], target: Failure | None, deadline: float) -> bool:
    def bad(f: Failure) -> bool:
        return target is None or f == target or f not in open_before
    return not any(bad(f.failure) for f in play(parse(changed(text, changes)), faults, bad, deadline).found)


def solve(text: str, faults: int, target: Failure | None = None) -> tuple[list[Change], Played]:
    """One change if one is enough. Otherwise a set from which nothing can be left out."""
    spec, deadline = parse(text), time.thread_time() + MAX_SECONDS
    before = {f.failure for f in play(spec, faults).found}
    if not before or (target and target not in before):
        return [], play(spec, faults)
    every = options(spec)
    if target:
        for c in every:
            if _closes(text, [c], faults, before, target, deadline):
                return [c], play(parse(changed(text, [c])), faults)
    if not _closes(text, every, faults, before, target, deadline):
        return [], play(spec, faults)
    kept = list(every)
    # Try to do without other teams first: a change in our own worker costs nobody else a release.
    for c in sorted(every, key=lambda c: c.ours):
        rest = [k for k in kept if k is not c]
        if _closes(text, rest, faults, before, target, deadline):
            kept = rest
    return kept, play(parse(changed(text, kept)), faults)

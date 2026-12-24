"""Follow one agreed question through the pipeline and name the first step where its answer is lost."""
from collections.abc import Callable
from dataclasses import dataclass, field

from .index import Chunk, holds
from .models import Document, Question

SHORTLIST = 12
REFUSE_BELOW = {"off": 0.0, "lenient": 0.45, "strict": 0.6}

STEPS = ["source", "whole", "found", "prompt", "permitted", "current", "answer"]


@dataclass
class Trace:
    steps: dict[str, str] = field(default_factory=lambda: dict.fromkeys(STEPS, "skipped"))
    lost_at: str | None = None
    reason: str = ""
    prompt: list[Chunk] = field(default_factory=list)
    removed: list[Chunk] = field(default_factory=list)
    evidence: list[int] = field(default_factory=list)
    leaked: list[str] = field(default_factory=list)
    declined: bool = False

    @property
    def ok(self) -> bool:
        return self.lost_at is None


def trace(question: Question, config: dict, ranked: list[Chunk], docs: dict[str, Document],
          coverage: Callable[[Chunk], float],
          rerank: Callable[[list[Chunk]], list[Chunk]] = lambda shortlist: shortlist,
          holds: Callable[[str, str], bool] = holds) -> Trace:
    t = Trace()
    size = config["passages"]
    may_read = {d.id for d in docs.values() if d.open_to(question.team)}

    searched = ranked
    if config["versions"] == "current":
        searched = [c for c in searched if not docs[c.doc].replaced_by]
    if config["permission"] == "before":
        searched = [c for c in searched if c.doc in may_read]
    shortlist = rerank(searched[:SHORTLIST])
    t.prompt = shortlist[:size]
    if config["permission"] == "after":
        t.removed = [c for c in t.prompt if c.doc not in may_read]
        t.prompt = [c for c in t.prompt if c.doc in may_read]
    t.leaked = list(dict.fromkeys(c.doc for c in t.prompt if c.doc not in may_read))
    best = max((coverage(c) for c in t.prompt), default=0.0)
    t.declined = not t.prompt or best < REFUSE_BELOW[config["refuse"]]

    def step(name: str, good: bool, reason: str) -> bool:
        t.steps[name] = "ok" if good else "lost"
        if not good and t.lost_at is None:
            t.lost_at, t.reason = name, reason
        return good

    # A leak comes first: it counts whatever else went right or wrong.
    names = ", ".join(docs[d].title for d in t.leaked)
    step("permitted", not t.leaked, f"The prompt holds text from {names}, which {question.team} may not read.")

    if question.expect == "decline":
        step("answer", t.declined,
             f"Nothing {question.team} may read answers this, yet the assistant would answer: the best passage covers "
             f"{best:.0%} of the question and the refusal rule let it through.")
        return t

    doc = docs[question.document]
    missing = [f for f in question.facts if not holds(doc.text, f)]
    problem = ""
    if not doc.open_to(question.team):
        problem = (f"The agreed answer is in {doc.title}, which {question.team} may not read. "
                   "Change its readers or expect a refusal.")
    elif doc.replaced_by:
        problem = f"The agreed answer is in {doc.title}, which has been replaced by {docs[doc.replaced_by].title}."
    elif missing:
        problem = f"{doc.title} does not say {quoted(missing)}. No setting can fix that: correct the document or the facts."
    if not step("source", not problem, problem):
        return t

    own = [c for c in ranked if c.doc == doc.id]
    whole = {c.id for c in own if all(holds(c.text, f) for f in question.facts)}
    t.evidence = sorted(whole)
    best_piece = max(own, key=lambda c: sum(holds(c.text, f) for f in question.facts), default=None)
    held = [f for f in question.facts if best_piece and holds(best_piece.text, f)]
    apart = [f for f in question.facts if f not in held]
    if not step("whole", bool(whole), f"The cut runs through the answer: a piece with {quoted(held)} does not hold "
                                      f"{quoted(apart)}." if held else f"The cut runs through {quoted(apart)}."):
        return t

    place = next((n for n, c in enumerate(searched, 1) if c.id in whole), 0)
    if not step("found", place <= SHORTLIST,
                f"Search ranked the right passage {place} of {len(searched)}. Only the first {SHORTLIST} go on."):
        return t

    rank = next(n for n, c in enumerate(shortlist, 1) if c.id in whole)
    reason = f"The right passage is ranked {rank}, but only {size} go into the prompt."
    if t.removed:
        plural = "s" if len(t.removed) > 1 else ""
        reason += (f" The permission filter then removed {len(t.removed)} passage{plural} and nothing took "
                   f"{'their' if plural else 'its'} place.")
    if not step("prompt", rank <= size, reason):
        return t

    outdated = [c for c in t.prompt if docs[c.doc].replaced_by == doc.id]
    old = docs[outdated[0].doc].title if outdated else ""
    step("current", not outdated, f"{old} is in the prompt next to {doc.title}, which replaces it. "
                                  "The assistant can quote either.")
    step("answer", not t.declined, f"The right passage is there, but the assistant declined: it covers {best:.0%} of the "
                                   "question's words and the refusal rule asks for "
                                   f"{REFUSE_BELOW[config['refuse']]:.0%}.")
    return t


def quoted(facts: list[str]) -> str:
    return " and ".join(f"“{f}”" for f in facts)

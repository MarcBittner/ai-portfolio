"""Find the exception the map forgot: what do the wrongly answered tickets have in common?

Conditions are searched on three of every five tickets and must hold again on the two kept back."""
import re
from collections import Counter
from itertools import pairwise

from .model import PERSON, Answer, Condition, Map, Settings, Step
from .replay import check_map, holds, router, shown_order
from .stats import fisher_more
from .tickets import Dataset, Ticket

FEWEST = 5        # wrong tickets a pattern must explain
DOUBT = 0.05      # after multiplying by the number of conditions tried
CHECK_DOUBT = 0.01
TRIES = 5         # candidates per step that may be tested on the tickets kept back
STOP = set("""a about after again all also am an and any are as at be been before but by can cannot could did do does for
from get had has have hello help here hi how i if in into is it its just me my no not now of on or our please regards
said same she he so some still thank thanks that the their them then there they this to too try tried trying up us was
we were what when which who why will with would you your best dear cant don doesn name email phone link""".split())  # noqa: SIM905


def _terms(text: str) -> set[str]:
    words = re.findall(r"[^\W_][\w-]*", re.sub(r"\[[^\]]*\]", " . ", text))
    out = {w for w in words if len(w) > 2 and w not in STOP and not w.isdigit()}
    for phrase in re.split(r"[^\w\s-]+", re.sub(r"\[[^\]]*\]", ".", text)):
        pair = phrase.split()
        out |= {f"{a} {b}" for a, b in pairwise(pair) if a not in STOP and b not in STOP}
    return out


class _Look:
    """Tickets of one step as bit sets, so that thousands of conditions are cheap to count."""

    def __init__(self, tickets: list[Ticket], answer: str, fields: list[str]):
        self.tickets, self.fields = tickets, fields
        self.wrong = sum(1 << i for i, t in enumerate(tickets) if t.did != answer)
        self.total, self.all_wrong, self.tried = len(tickets), self.wrong.bit_count(), 0
        others = Counter(t.did for t in tickets if t.did != answer)
        self.did = {a: sum(1 << i for i, t in enumerate(tickets) if t.did == a) 
                    for a, n in others.most_common(8) if n >= FEWEST}
        self.field_sets, self.word_sets = self._fields(), self._words()

    def counts(self, bits: int) -> tuple[int, int]:
        bad = (bits & self.wrong).bit_count()
        return bad, bits.bit_count() - bad

    def score(self, bits: int, answer: str | None) -> float:
        """Tickets put right minus tickets spoiled. Handing over counts half: no wrong reply, but no time won."""
        if answer is None:
            bad, good = self.counts(bits)
            return (bad - good) / 2
        hit = (bits & self.did[answer]).bit_count()
        return hit - (bits.bit_count() - hit)

    def _fields(self) -> dict[tuple[str, str], int]:
        sets: dict[tuple[str, str], int] = {}
        for i, t in enumerate(self.tickets):
            for f in self.fields:
                if v := t.fields.get(f, ""):
                    sets[f, v] = sets.get((f, v), 0) | 1 << i
        useful = {k: b for k, b in sets.items() if b.bit_count() < self.total and self.counts(b)[0] >= FEWEST}
        self.tried += len(useful)
        return useful

    def _words(self) -> dict[str, int]:
        seen = [_terms(t.text) for t in self.tickets]
        often = Counter(w for i, ws in enumerate(seen) if self.wrong >> i & 1 for w in ws)
        words = [w for w, n in sorted(often.items(), key=lambda kv: (-kv[1], kv[0]))[:400] if n >= 3]
        self.tried += len(words)
        # Counted with the same test the replay uses, so the promise and the replay agree.
        out = {}
        for w in words:
            c, first = Condition(words=[w]), w.split()[0]
            out[w] = sum(1 << i for i, t in enumerate(self.tickets) if first in t.text and holds(c, t))
        return out

    def by_field(self, answer: str | None) -> list[tuple[int, list[Condition]]]:
        out = [(b, [Condition(field=f, value=v)]) for (f, v), b in self.field_sets.items()]
        top = sorted(self.field_sets.items(), key=lambda kv: -self.counts(kv[1])[0])[:40]
        for n, ((f1, v1), b1) in enumerate(top):
            for (f2, v2), b2 in top[n + 1:]:
                if f1 == f2:
                    continue
                self.tried += 1
                both = b1 & b2
                if self.score(both, answer) >= max(self.score(b1, answer), self.score(b2, answer)) + 3:
                    out.append((both, [Condition(field=f1, value=v1), Condition(field=f2, value=v2)]))
        return out

    def by_words(self, answer: str | None) -> list[tuple[int, list[Condition]]]:
        sets = self.word_sets
        ranked = sorted(sets, key=lambda w: (-self.score(sets[w], answer), -len(w.split()), w))
        out = []
        for start in ranked[:3]:
            chosen, bits = [start], sets[start]
            while len(chosen) < 6:
                left = [w for w in ranked if w not in chosen]
                self.tried += len(left)
                best = max(left, key=lambda w: (self.score(bits | sets[w], answer), len(w.split())), default=None)
                if best is None or self.score(bits | sets[best], answer) < self.score(bits, answer) + 2:
                    break
                chosen.append(best)
                bits |= sets[best]
            out.append((bits, [Condition(words=chosen)]))
        return out


def _candidates(look: _Look) -> list[tuple[int, list[Condition]]]:
    """Best first. A field is a firmer sign than words, so words must explain a tenth more to come first."""
    found = []
    for answer in [*look.did, None]:
        found += [(look.score(b, answer), b, c) for b, c in look.by_field(answer)]
        found += [(look.score(b, answer) / 1.1, b, c) for b, c in look.by_words(answer)]
    found.sort(key=lambda x: (-x[0], len(x[2])))
    return [(b, c) for score, b, c in found if score > 0 and look.counts(b)[0] >= FEWEST]


def find(d: Dataset, m: Map, answers: list[Answer], settings: Settings) -> dict:
    check_map(m, answers, d)
    send_to = router(m)
    at: dict[str, list[int]] = {}
    for i, t in enumerate(d.tickets):
        if step := send_to(t):
            at.setdefault(step.id, []).append(i)
    held, dropped, tried = [], [], 0
    for step in shown_order(m):
        if step.answer == PERSON:
            continue
        look_t, check_t = d.split(at.get(step.id, []))
        look = _Look(look_t, step.answer, d.fields)
        if look.all_wrong < FEWEST:
            continue
        ranked = _candidates(look)
        tried += look.tried
        tests = 0
        for bits, conditions in ranked:
            bad, good = look.counts(bits)
            luck = min(1.0, fisher_more(bad, bad + good, look.all_wrong, look.total) * look.tried)
            if luck > DOUBT:
                continue
            tests += 1
            inside = [t for t in check_t if all(holds(c, t) for c in conditions)]
            c_bad = sum(t.did != step.answer for t in inside)
            c_wrong = sum(t.did != step.answer for t in check_t)
            again = fisher_more(c_bad, len(inside), c_wrong, len(check_t)) if inside else 1.0
            ok = again <= CHECK_DOUBT and c_bad > len(inside) - c_bad
            found = [t for i, t in enumerate(look_t) if bits >> i & 1]
            entry = _entry(m, step, conditions, found, {a.name for a in answers}) | {
                "look": {"wrong": bad, "right": good}, "check": {"wrong": c_bad, "right": len(inside) - c_bad},
                "step_wrong": look.all_wrong, "luck": luck}
            if ok:
                held.append(entry)
                break
            dropped.append(entry)
            if tests == TRIES:
                break
    dropped.sort(key=lambda e: e["look"]["right"] - e["look"]["wrong"])
    return {"held": held, "dropped": dropped[:3], "tried": tried}


def _entry(m: Map, step: Step, conditions: list[Condition], found: list[Ticket], known: set[str]) -> dict:
    top = step.exception_of or step.id
    when = (step.when if step.exception_of else []) + conditions
    usual, times = Counter(t.did for t in found).most_common(1)[0]
    answer = usual if times >= 0.6 * len(found) and usual in known else PERSON
    n = 1
    while any(s.id == f"{top}-{n}" for s in m.steps):
        n += 1
    new = Step(id=f"{top}-{n}", when=when, answer=answer, exception_of=top)
    return {"of": step.id, "of_answer": step.answer, "step": new.model_dump(), "say": new.say(),
            "agents": [{"answer": a, "times": k} for a, k in Counter(t.did for t in found).most_common(4)],
            "examples": [{"id": t.id, "message": t.masked[:600], "did": t.did} for t in found if t.did != step.answer][:3]}

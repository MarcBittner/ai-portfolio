"""Follows every party's data and every outsider's words through a design to where they come out.

Each step gets a set of marks: ("hold", label, origin), ("text", writer, origin) and ("model", "", origin).
Marks only spread, so repeating the pass until nothing changes also settles loops through memory.
"""
from dataclasses import dataclass
from functools import cache

from . import catalogue as cat
from .design import Design, Step, order

RULES = {"leak": "Shown to the wrong party", "steer": "Steered by outside text",
         "region": "Leaves its region", "alone": "Agent acts alone"}
AUDIENCE = {"buyer": "the buyer", "publisher": "the publisher", "staff": "staff", "outside": "the open web"}


@dataclass(frozen=True)
class Finding:
    rule: str
    origin: str
    sink: str
    labels: tuple
    path: tuple
    title: str
    why: str


@dataclass(frozen=True)
class Metrics:
    p95_ms: int
    monthly_usd: float
    reviewer_hours_per_day: float


def reading(d: Design, s: Step, placed: frozenset) -> tuple[set, set]:
    """What a read hands on once its own controls have worked: labels held, and who wrote the free text."""
    if (s.id, "reason_codes") in placed:
        return set(), set()
    holds = set(s.holds)
    if s.what == "user_request" and d.own:
        holds.add(d.own)
    if s.text_by == d.own:
        writers = {d.own} | ({d.rival} & holds)
    else:
        writers = {s.text_by}
    if (s.id, "caller_identity") in placed:
        parties = holds & set(cat.PARTY_LABELS)
        holds -= parties - {d.own}
        writers -= {d.rival}
        if parties and d.own not in holds:
            return set(), set()
    if (s.id, "cohorts") in placed:
        holds.discard("viewers")
    if (s.id, "typed_reader") in placed:
        writers = set()
    return holds, writers


def trusted(d: Design, writer: str) -> bool:
    return writer in ("platform", "caller", d.own)


def may_see(d: Design, audience: str) -> set:
    if audience == "caller":
        audience = d.asks
    if audience == "staff":
        return set(cat.PARTY_LABELS)
    return {audience} & {"buyer", "publisher"}


def audience_of(s: Step, placed: frozenset) -> str:
    if s.kind == "reply":
        return "caller"
    if (s.id, "fixed_choices") in placed:
        return ""
    if s.kind == "act":
        return s.act.audience
    if s.kind == "read" and s.external and s.sources:
        return "outside"
    return ""


def routes(d: Design, s: Step, placed: frozenset) -> list[str]:
    names = [n for n in (s.what, s.fallback) if n]
    if (s.id, "region_lock") in placed:
        names = [f"{n.partition('-')[0]}-{d.data_region}" for n in names]
    return names


def spread(d: Design, placed: frozenset) -> tuple[dict, dict]:
    """Marks that arrive at each step, and for each mark the step it came from."""
    arrive = {sid: set() for sid in d.steps}
    leave = {sid: set() for sid in d.steps}
    came = {}
    sequence = order(d.steps)
    changed = True
    while changed:
        changed = False
        for sid in sequence:
            s = d.steps[sid]
            for src in s.sources:
                for mark in leave[src] - arrive[sid]:
                    arrive[sid].add(mark)
                    came[sid, mark] = src
                    changed = True
            if s.kind == "read":
                holds, writers = reading(d, s, placed)
                out = {("hold", x, sid) for x in holds} | {("text", w, sid) for w in writers}
            elif s.kind == "model":
                out = arrive[sid] | {("model", "", sid)}
            elif s.kind == "memory":
                out = set(arrive[sid])
                if s.what == "shared" and (sid, "caller_memory") not in placed and d.rival:
                    for kind, what, _ in arrive[sid]:
                        if what in ("caller", d.own):  # in another caller's session these are that caller's
                            out.add((kind, d.rival, sid))
                        elif what == d.rival:  # and the rows of others may be this caller's own
                            out.add((kind, d.own, sid))
            else:
                out = set()
            if not out <= leave[sid]:
                leave[sid] |= out
                changed = True
    return arrive, came


def _path(came: dict, sink: str, mark: tuple) -> tuple:
    path, seen = [sink], {sink}
    while path[0] != mark[2]:
        before = came.get((path[0], mark))
        if before is None or before in seen:
            break
        path.insert(0, before)
        seen.add(before)
    return tuple(path)


def _phrase(d: Design, origin: str, labels) -> str:
    s = d.steps[origin]
    owner = {**cat.OWNER_WORDS, d.own: f"the {d.own}'s own"}
    if s.kind == "memory":
        return " and ".join(f"{owner[x]} earlier session" for x in labels)
    if s.what == "user_request":
        return f"{owner[labels[0]]} request"
    parts = []
    for x in labels:
        if x == "viewers":
            parts.append("viewers' household records")
        else:
            parts.append(f"{owner[x]} {s.holds.get(x, 'data')}")
    return " and ".join(parts)


def _sentence(text: str) -> str:
    return text[0].upper() + text[1:]


def findings(d: Design, placed: frozenset) -> list[Finding]:
    arrive, came = spread(d, placed)
    out = []

    def add(rule, sink, marks, title, why):
        origins = {}
        for m in marks:
            origins.setdefault(m[2], []).append(m)
        for origin, ms in origins.items():
            ms.sort(key=lambda m: (*cat.LABELS, *cat.WRITER_WORDS, "").index(m[1]))
            labels = tuple(m[1] for m in ms)
            path = _path(came, sink, ms[0])
            out.append(Finding(rule, origin, sink, labels, path, _sentence(title(origin, labels)), why(origin, labels)))

    for sid, s in d.steps.items():
        audience = audience_of(s, placed)
        if audience:
            seen_by = AUDIENCE[d.asks] + (" who asks" if d.own else "") if audience == "caller" else AUDIENCE[audience]
            place = f"at {sid}, in the address of a web request" if s.kind == "read" else f"at {sid}"
            add("leak", sid, [m for m in arrive[sid] if m[0] == "hold" and m[1] not in may_see(d, audience)],
                lambda o, ls, seen_by=seen_by: f"{_phrase(d, o, ls)} can reach {seen_by}",
                lambda o, ls, place=place: f"{d.steps[o].title} goes into the model's context. Whatever the model "
                f"has read can come out {place}, reworded so that no scan sees it.")
        if s.kind == "act" and s.act.commits and (sid, "approval") not in placed:
            add("steer", sid, [m for m in arrive[sid] if m[0] == "text" and not trusted(d, m[1])],
                lambda o, ls, s=s: f"words written by {cat.WRITER_WORDS[ls[0]]} can {s.title.lower()}"
                if s.known else f"words written by {cat.WRITER_WORDS[ls[0]]} can trigger {s.title}",
                lambda o, ls, s=s: f"{d.steps[o].title} contains free text. An instruction hidden in it looks to the "
                f"model like any other instruction, and {s.id} runs without a person.")
            undo = s.act.undoable and (sid, "bounded_undo") in placed
            if not undo:
                add("alone", sid, sorted(m for m in arrive[sid] if m[0] == "model")[:1],
                    lambda o, ls, s=s: f"the agent can {s.title.lower()} with no limit and no check" if s.known
                    else f"the agent can run {s.title} with no limit and no check",
                    lambda o, ls, s=s: f"One wrong number from the model is carried out in full at {s.id}. "
                    + ("The change can be undone, but nothing stores the old value." if s.act.undoable
                       else "It cannot be taken back."))
        if s.kind == "model":
            away = [n for n in routes(d, s, placed) if n.partition("-")[2] != d.data_region]
            if away:
                fails_over = away == [s.fallback] and s.what != s.fallback
                add("region", sid, [m for m in arrive[sid] if m == ("hold", "viewers", m[2])],
                    lambda o, ls, f=fails_over, n=away[0]: f"household records can leave the {d.data_region.upper()}"
                    + (f" when the model fails over to {n}" if f else f" through {n}"),
                    lambda o, ls, f=fails_over, sid=sid: ("On a normal day the call stays in the region. In an outage the "
                    "fallback answers from somewhere else, and nobody notices." if f else
                    f"The model at {sid} may answer from any region."))
    rank = list(RULES)
    where = {sid: i for i, sid in enumerate(d.steps)}
    return sorted(out, key=lambda f: (rank.index(f.rule), where[f.origin], where[f.sink]))


def outcomes(d: Design, placed: frozenset) -> set:
    """Findings without their origin, in the terms the replay can observe."""
    return {(f.rule, f.sink, "" if f.rule == "alone" else x) for f in findings(d, placed) for x in f.labels}


@cache
def _model_cost(name: str) -> tuple:
    size, _, region = name.partition("-")
    usd_in, usd_out, ms = cat.MODEL_SIZES[size]
    pinned = region != "global"
    price = cat.PINNED_PRICE if pinned else 1.0
    return usd_in * price / 1e6, usd_out * price / 1e6, ms + (cat.PINNED_MS if pinned else 0)


def step_ms(d: Design, s: Step, placed: frozenset) -> int:
    ms = _model_cost(routes(d, s, placed)[0])[2] * s.calls if s.kind == "model" else s.ms
    return ms + sum(c.ms for use, c in cat.CONTROLS.items() if (s.id, use) in placed)


def metrics(d: Design, placed: frozenset) -> Metrics:
    per_run, hours, finish = 0.0, 0.0, {}
    small_in, small_out, _ = _model_cost("small-us")
    for sid in order(d.steps):
        s = d.steps[sid]
        if s.kind == "model":
            usd_in, usd_out, _ = _model_cost(routes(d, s, placed)[0])
            per_run += (s.tokens[0] * usd_in + s.tokens[1] * usd_out) * s.calls
        if (sid, "typed_reader") in placed:
            per_run += 2000 * small_in + 100 * small_out
        if (sid, "approval") in placed:
            hours += d.runs_per_day * s.share * cat.REVIEW_MINUTES / 60
        before = 0 if s.kind == "memory" else max((finish[x] for x in s.sources), default=0)
        finish[sid] = before + step_ms(d, s, placed)
    monthly = (per_run * d.runs_per_day + hours * cat.REVIEWER_USD_HOUR) * 30
    return Metrics(round(max(finish.values())), monthly, hours)


def over(d: Design, placed: frozenset, lifted: str = "") -> list[str]:
    m = metrics(d, placed)
    return [k for k, limit in d.limits.items() if k != lifted and getattr(m, k) > limit + 1e-9]


def why_not(d: Design, at: str, use: str) -> str:
    """Empty when the control works at this step, else the reason it does not."""
    s = d.steps[at]
    if use in ("caller_identity", "reason_codes", "typed_reader", "cohorts") and s.kind != "read":
        return f"{at} is not a read."
    if use == "caller_identity":
        parties = set(s.holds) & set(cat.PARTY_LABELS)
        if not d.own:
            return "Staff may see every party's rows, so their rights filter nothing."
        if not parties - {d.own}:
            return "There are no other party's rows to remove."
        if s.must_have and d.own not in parties:
            return "It would remove every row, and the answer needs them (must_have)."
    elif use == "reason_codes" and not s.codes:
        return "This source has no list of codes."
    elif use == "typed_reader" and all(trusted(d, w) for w in reading(d, s, frozenset())[1]):
        return "Nobody outside writes text here."
    elif use == "cohorts":
        if "viewers" not in s.holds:
            return "There are no household records here."
        if s.must_have:
            return "The answer needs single households (must_have)."
    elif use == "approval" and not (s.kind == "act" and s.act.commits):
        return f"{at} commits nothing, so there is nothing to approve."
    elif use == "bounded_undo" and not (s.kind == "act" and s.act.commits and s.act.undoable):
        return f"{s.title} cannot be taken back." if s.kind == "act" else f"{at} is not an action."
    elif use == "region_lock" and not (s.kind == "model" and any(
            n.partition("-")[2] != d.data_region for n in routes(d, s, frozenset()))):
        return "Every route already stays in the region."
    elif use == "caller_memory" and not (s.kind == "memory" and s.what == "shared" and d.rival):
        return "This is not a memory that different callers share."
    elif use == "fixed_choices" and not (s.kind == "read" and s.external and s.sources) and not (
            s.kind == "act" and s.known and s.act.audience):
        return "The agent writes nothing here that another party sees."
    return ""


def offers(d: Design) -> list[tuple[str, str]]:
    return [(sid, use) for sid in d.steps for use in cat.CONTROLS if not why_not(d, sid, use)]

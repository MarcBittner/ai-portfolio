"""Reads a run: may this plan go ahead, what breaks it, and which change was tried and helps."""
from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta

from .run import DAY, DAYS, NEW_CAUSES, Plan, Result, World, at, run

HOLD = 5  # days the old service must stay current after everyone has moved
DAY_ONE = date(2026, 11, 2)
CAUSES = {
    "gap": "Claims that came after the copy took its list and before both services were written. The new service never gets them",
    "opening": "Copied balances. Claims already written to both are inside the copied balance too, and the old mistakes come along",
    "double": "Claims that reached the new service twice, once from the copy and once live, or in a file that was sent again",
    "stale": "Corrections that were taken for repeats, because the new service looks only at the claim number",
    "unfinished": "Answers given before the copy was complete",
    "stopped": "Answers from the old service after it stopped getting claims",
    "resent": "Old service: a pharmacy file that was sent again is counted twice",
    "year": "Old service: claims for last year are counted in this year",
    "limit": "Old service: it cuts a balance at the limit and forgets the rest, so a later correction takes off too much",
}
KINDS = {"claim": "a claim", "pharmacy": "a pharmacy file", "correction": "a corrected claim", "reversal": "a claim taken back",
         "resent": "a pharmacy file sent twice"}


@dataclass
class Judgement:
    kind: str
    title: str
    text: str
    fix: dict | None
    fix_label: str
    before: int
    after: int | None
    result: Result
    missing: list[str]


def day_name(day: int) -> str:
    d = DAY_ONE + timedelta(days=day - 1)
    return f"{d:%a} {d.day} {d:%b}"


def any_of(words: list[str]) -> str:
    return " or ".join(x for x in (", ".join(words[:-1]), words[-1]) if x)


def bad(r: Result) -> int:
    """Wrong answers this plan causes. What the old service got wrong all along is not among them."""
    return sum(r.causes[c] for c in (*NEW_CAUSES, "stopped"))


def later(p: Plan, first: int) -> dict:
    """Moves the first group, and the steps after it only as far as they must go."""
    if p.back and first > p.back:
        return {}
    everyone = min(DAYS, max(p.all, first + max(1, p.all - p.first))) if first > p.first else p.all
    out = {"first": first, "all": everyone}
    if p.stop and p.stop < everyone + HOLD:
        out["stop"] = everyone + HOLD if everyone + HOLD <= DAYS else None
    return {k: v for k, v in out.items() if getattr(p, k) != v}


def advice(p: Plan) -> str:
    """For a plan that no offered change can save."""
    return (" Go back later, or start" if p.back else " Start") + " the copy earlier or give it more rows an hour."


def candidates(p: Plan, r: Result, only: str = "") -> list[tuple[dict, str]]:
    copy = max(p.copy, 2)
    early = {k: v for k, v in {"dual": copy - 1, "copy": copy}.items() if getattr(p, k) != v}
    done = r.ready // DAY + 2 if r.ready is not None else None
    keep = p.all + HOLD
    options = {
        "gap": (early, "Write to both before the copy starts"),
        "opening": ({"source": "claims"}, "Copy the claims, not the balances"),
        "double": ({"key": "version"}, "Recognise a claim by number and version"),
        "stale": ({"key": "version"}, "Recognise a claim by number and version"),
        "unfinished": (later(p, done) if done and done < DAYS else {}, "Switch after the copy is complete"),
        "stopped": ({"stop": keep if keep <= DAYS and p.back is None else None}, "Keep the old service written for longer"),
    }
    causes = [only] if only else sorted((c for c in options if r.causes[c]), key=lambda c: -r.causes[c])
    return [options[c] for c in causes if options[c][0]]


def by_luck(p: Plan, r: Result) -> tuple[str, str] | None:
    """A hole in the plan that no claim happened to fall into: which cause it belongs to, and the hole in words."""
    if p.dual > p.copy:
        return "gap", f"The copy takes its list on {day_name(p.copy)}, and the new service gets claims only from {day_name(p.dual)}. " \
                      "A claim that comes between the two is lost."
    if p.source == "balances":
        return "opening", "A copied balance does not say which claims are inside it. A claim that comes while the copy runs can be counted twice."
    if p.key == "none":
        return "double", "The new service recognises nothing. If the copy job is started again or a file is sent twice, the same claims count twice."
    if p.key == "number":
        return "stale", "The new service looks only at the claim number, so it would take a correction for a repeat."
    if r.ready is not None and r.ready > at(p.first):
        return "unfinished", f"The first families move on {day_name(p.first)}, but the copy is complete only on {day_name(r.ready // DAY + 1)}."
    if p.back and p.stop:
        return "stopped", f"Members are answered by the old service again from {day_name(p.back)}, but it gets no claims from {day_name(p.stop)}. " \
                          "Any claim after that is missing from its answers."
    return None


def unseen(p: Plan, r: Result, world: World, first: int) -> list[str]:
    if r.ready is None:
        return []
    begin, end = r.ready, at(first)
    met = {k for t, k in world.kinds if begin <= t < end}
    return [k for k in KINDS if k in {k for _, k in world.kinds} and k not in met]


def judge(p: Plan, world: World) -> Judgement:
    r = run(p, world)
    before = bad(r)
    if before:
        top = max((*NEW_CAUSES, "stopped"), key=lambda c: r.causes[c])
        fix, label, after = None, "", None
        for change, words in candidates(p, r):
            tried = bad(run(replace(p, **change), world, daily=False))
            if tried < before and (after is None or tried < after):
                fix, label, after = change, words, tried
        if fix is None:  # faults that hide each other need more than one change
            change = {k: v for part, _ in candidates(p, r) for k, v in part.items()} | {"source": "claims", "key": "version"}
            tried = bad(run(replace(p, **change), world, daily=False))
            if tried < before:
                fix, label, after = change, "Repair the copy, the order and the key together", tried
        rest = "" if fix else " No change that was tried helps." + advice(p)
        people = len({w.member for w in r.wrong if w.cause in (*NEW_CAUSES, "stopped")})
        return Judgement("wrong", f"Do not run this plan: {before:,} wrong answers",
                         f"The move itself makes {before:,} of {sum(r.answers.values()):,} answers wrong, for {people:,} "
                         f"member{'' if people == 1 else 's'}. Most of them: {CAUSES[top][0].lower() + CAUSES[top][1:]}.{rest}",
                         fix, label, before, after, r, [])
    if r.ready is None:
        return Judgement("unfinished", "The copy does not finish in these four weeks",
                         "Give the copy more rows an hour or start it earlier.", None, "", 0, None, r, [])
    if hole := by_luck(p, r):
        fix, label = next(iter(candidates(p, r, hole[0])), (None, ""))
        if fix and bad(run(replace(p, **fix), world, daily=False)):
            fix, label = None, ""
        text = f"{hole[1]} In these four weeks that did no harm. In others it can." + ("" if fix else advice(p))
        return Judgement("luck", "Not yet: no wrong answer, but only by luck", text,
                         fix, label, 0, 0, r, [])
    missing = unseen(p, r, world, p.first)
    if missing:
        first = next((d for d in range(p.first + 1, DAYS) if not unseen(p, r, world, d)), None)
        text = (f"No wrong answers, but the two services were compared from {day_name(r.ready // DAY + 1)} to {day_name(p.first)} only. "
                f"In that time there was no {any_of([KINDS[k].split(' ', 1)[1] for k in missing])}, so nobody knows yet how the new "
                f"service takes {'it' if len(missing) == 1 else 'them'}.")
        fix = later(p, first) if first else None
        if not fix:
            text += " No later day that this plan allows is enough." + advice(p)
        return Judgement("blind", "Not yet: the comparison has not seen everything", text, fix or None,
                         f"Compare until {day_name(first)}" if fix else "", 0, 0, r, missing)
    if p.stop is not None and p.stop < p.all + HOLD:
        days = max(0, p.stop - p.all)
        stop = p.all + HOLD if p.all + HOLD <= DAYS else None
        return Judgement("no-way-back", f"No way back after {day_name(p.stop)}",
                         f"The old service stops getting claims {days} day{'' if days == 1 else 's'} after everyone has moved. If a fault shows up "
                         f"later, going back means wrong answers from the old service. This desk asks for {HOLD} days.",
                         {"stop": stop}, "Keep the old service written for longer", 0, 0, r, [])
    if p.back:
        return Judgement("back", f"Going back on {day_name(p.back)} works",
                         "The old service still had every claim, so members get the same answers as if nobody had moved. "
                         "Its own old faults come back with it.", None, "", 0, None, r, [])
    gone = sum(r.causes[c] for c in ("resent", "year", "limit"))
    moved = f"On {day_name(p.all)} the answer changes for {len(r.changes)} member{'' if len(r.changes) == 1 else 's'}, " \
            "because the old service had it wrong. Tell member services before that day." if r.changes else \
            "No member's answer changes on the day everyone moves."
    return Judgement("go", "This plan can run",
                     f"The new service gives {r.answers['new']:,} answers and none is wrong. The old one gives {gone:,} wrong ones until then, "
                     f"all from its own old faults. {moved}", None, "", 0, None, r, [])


def runbook(p: Plan, world: World, j: Judgement | None = None) -> str:
    j = j or judge(p, world)
    r = j.result
    ready = day_name(r.ready // DAY + 1) if r.ready is not None else "not in these four weeks"
    key = {"none": "nothing (each message is a new row)", "number": "claim number", "version": "claim number and version"}[p.key]
    what = "claim rows" if p.source == "claims" else "family balances"
    differ = r.differ.get(p.first, (0, 0, 0))
    steps = [
        (p.dual, "Write claims to both services", f"The new one recognises a claim by {key}. Members see no change.",
         "Stop the second write and empty the new table."),
        (p.copy, f"Start the copy of {r.copied:,} {what} at {p.rate:,} an hour", f"Complete on {ready}. If the job dies, start it from the top.",
         "Stop the job and empty the new table. Then begin again with the first step."),
        (p.first, f"Answer {p.share}% of families from the new service",
         f"Before: compare all members. This rehearsal finds {differ[0]} that differ. "
         f"In {differ[1]} the old service is wrong, in {differ[2]} the new one.",
         "Point these families at the old service. It has every claim."),
        (p.all, "Answer everyone from the new service", f"The answer changes for {len(r.changes)} members. Send member services the list first.",
         "Point everyone at the old service. It has every claim until the next step."),
        (p.stop, "Stop writing to the old service",
         f"Not before {HOLD} days without a wrong answer. Keep the old table, read only.",
         "None without a copy back. This is the step to be sure about."),
        (None, "Remove the old table", "When nobody has read it for a month and the year-end reports have run.", "Restore the backup."),
    ]
    out = ["CUTOVER OF MEMBER BALANCES TO THE NEW SERVICE",
           f"Rehearsal: {j.title}." + ("" if j.kind in ("go", "back") else " DO NOT USE THIS RUNBOOK YET."), ""]
    for i, (day, title, check, way_back) in enumerate(steps, 1):
        when = f"{day_name(day)}, 06:00" if day else "Later"
        out += [f"{i}. {when}: {title}", f"   {check}", f"   Way back: {way_back}", ""]
    out += ["Stop and go back when the new service gives an answer that the claims do not support.",
            "A difference between the services is not enough: look at the claims to see which one is wrong."]
    return "\n".join(out)


def as_dict(p: Plan) -> dict:
    return {k: v for k, v in asdict(p).items() if k != "batch"}

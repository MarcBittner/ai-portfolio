"""Decides whether a requested course would close the gap, from results per person and interview notes."""
from collections import defaultdict
from dataclasses import dataclass
from math import sqrt
from typing import Literal

from pydantic import BaseModel, Field

from .notes import Evidence, by_rules, flat
from .table import Person, parse

MIN_SIDE = 6            # people needed on each side of a comparison
MIN_CHECKED = 12        # people below target who must be watched before the skill ceiling counts
WORTH_FIXING = 0.10     # a cause that closes less of the gap than this is too small to act on
RULED_OUT = 0.25        # even the good end of the range closes less of the gap than this
NEARLY_ALL = 0.75       # once fixes close this much, the skill check can wait
EXPLAINED = 0.50        # below this, a cause raised in interviews but never measured blocks a course
MOST = 0.50             # share of people who cannot do it that justifies a course for all of them

COLUMN = {"course": "took_course", "skill": "skill_check", "tool": "working_tool", "guidance": "clear_guidance",
          "time": "enough_time", "goals": "goal_counts_it"}
WORK_CAUSES = ("tool", "guidance", "time", "goals")
LABEL = {"course": "Took the last course", "skill": "Can do it when watched", "tool": "Has a tool that supports the task",
         "guidance": "Has clear guidance", "time": "Has time to do it right", "goals": "Has a goal that counts it"}
FIX = {"tool": ("Fix the tool for everyone who lacks it", "System owner"),
       "guidance": ("Write a one-page job aid", "Learning team"),
       "time": ("Cut the load for everyone who is over it", "Operations"),
       "goals": ("Change what the goal sheet counts", "Line managers")}
Status = Literal["shown", "ruled_out", "unsettled", "tangled", "not_tested"]
Decision = Literal["no_gap", "build", "practice", "job_aid", "fix", "fix_then_build", "not_ready"]


class Settings(BaseModel):
    capacity_hours: int = Field(360, ge=0, le=100_000)
    job_aid_hours: int = Field(16, ge=1, le=2_000)
    practice_hours: int = Field(60, ge=1, le=2_000)


class Fix(BaseModel):
    text: str = Field(min_length=1, max_length=120)
    owner: str = Field(min_length=1, max_length=60)


class Request(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=80)
    sponsor: str = Field("Sponsor", max_length=80)
    ask: str = Field("", max_length=400)
    metric: str = Field(min_length=1, max_length=80)
    target: float = Field(gt=0, le=100)
    audience: int = Field(ge=1, le=1_000_000)
    course_hours: int = Field(ge=1, le=10_000)
    seat_minutes: int = Field(ge=1, le=6_000)
    miss_cost: float = Field(0, ge=0, le=1_000_000)
    must_do: bool = False
    csv: str = Field(max_length=150_000)
    notes: str = Field("", max_length=20_000)
    evidence: list[Evidence] | None = Field(None, max_length=5_000)
    labels: dict[str, str] = {}
    fixes: dict[str, Fix] = {}

    def label(self, key: str) -> str:
        return self.labels.get(key, LABEL[key])[:80]

    def fix(self, key: str) -> Fix:
        return self.fixes.get(key) or Fix(text=FIX[key][0], owner=FIX[key][1])


@dataclass
class Comparison:
    yes: int
    no: int
    raw_yes: float | None
    raw_no: float | None
    used_yes: int = 0
    used_no: int = 0
    like_yes: float = 0
    like_no: float = 0
    diff: float = 0
    low: float = 0
    high: float = 0

    @property
    def usable(self) -> bool:
        return min(self.used_yes, self.used_no) >= MIN_SIDE


class Option(BaseModel):
    key: str
    label: str
    status: Status
    why: str
    closes: float = 0
    low: float = 0
    high: float = 0
    diff: float | None = None
    raw_yes: float | None = None
    raw_no: float | None = None
    like_yes: float | None = None
    like_no: float | None = None
    people_yes: int = 0
    people_no: int = 0
    held_equal: list[str] = []
    ceiling: float | None = None
    said_for: int = 0
    said_against: int = 0


class Step(BaseModel):
    kind: Literal["watch", "separate", "measure", "fix", "build", "tell"]
    text: str
    owner: str
    people: list[str] = []


class Assessment(BaseModel):
    id: str
    title: str
    rate: float
    target: float
    gap: float
    people: int
    decision: Decision
    headline: str
    reason: str
    main_cause: str | None
    options: list[Option]
    next_steps: list[Step]
    evidence: list[Evidence]
    asks: list[str]
    asked_hours: int
    design_hours: int
    held: bool
    reached: int
    seat_hours_asked: int
    seat_hours: int
    value: float
    value_sum: str = ""
    skill_checked: int
    skill_failed: int

    def option(self, key: str) -> Option:
        return next(o for o in self.options if o.key == key)


def _t95(df: int) -> float:
    """Two-sided 95% t value, rounded up to the next smaller tabulated df."""
    table = ((120, 1.98), (60, 2.0), (30, 2.04), (20, 2.09), (15, 2.13), (10, 2.23), (7, 2.36), (5, 2.57), (4, 2.78),
             (3, 3.18), (2, 4.30))
    return next((t for floor, t in table if df >= floor), 12.71)


def _rate(people: list[Person]) -> float | None:
    tries = sum(p.opportunities for p in people)
    return 100 * sum(p.correct for p in people) / tries if tries else None


def _variance(people: list[Person]) -> float:
    """Variance of a group's rate in squared points. People, not single tries, are the independent unit."""
    n, tries, rate = len(people), sum(p.opportunities for p in people), _rate(people) / 100
    spread = sum((p.correct - rate * p.opportunities) ** 2 for p in people)
    return 1e4 * spread / tries ** 2 * n / (n - 1)


def compare(people: list[Person], column: str, held: list[str]) -> Comparison:
    """People with and without a condition, compared only inside groups that match on everything in `held`."""
    known = [p for p in people if p.has.get(column) is not None]
    yes, no = ([p for p in known if p.has[column] is side] for side in (True, False))
    out = Comparison(len(yes), len(no), _rate(yes), _rate(no))
    groups: dict[tuple, tuple[list, list]] = defaultdict(lambda: ([], []))
    for p in known:
        groups[_group(p, held)][0 if p.has[column] else 1].append(p)
    total = variance = 0.0
    strata = 0
    for a, b in groups.values():
        if min(len(a), len(b)) < 2:
            continue
        na, nb = sum(p.opportunities for p in a), sum(p.opportunities for p in b)
        w = na * nb / (na + nb)
        total += w
        strata += 1
        out.like_yes += w * _rate(a)
        out.like_no += w * _rate(b)
        variance += w * w * (_variance(a) + _variance(b))
        out.used_yes += len(a)
        out.used_no += len(b)
    if total:
        out.like_yes /= total
        out.like_no /= total
        out.diff = out.like_yes - out.like_no
        half = _t95(out.used_yes + out.used_no - 2 * strata) * sqrt(variance) / total
        out.low, out.high = out.diff - half, out.diff + half
    return out


def _group(p: Person, held: list[str]) -> tuple:
    return tuple(p.new if h == "new" else p.has.get(h) for h in held)


def observation_list(people: list[Person], size: int = 24) -> list[str]:
    """A fixed draw across every condition, so nobody can send only the strugglers."""
    order = sorted((p for p in people if p.has.get("skill_check") is None),
                   key=lambda p: ([str(p.has.get(c)) for c in COLUMN.values()], str(p.new), p.person))
    if len(order) <= size:
        return [p.person for p in order]
    return [order[int((i + 0.5) * len(order) / size)].person for i in range(size)]


def _short(x: float) -> str:
    return f"{x:.1f}".removesuffix(".0")


def _points(x: float) -> str:
    s = _short(x)
    return f"{s} point" if s == "1" else f"{s} points"


def _of(x: float, gap: float) -> str:
    return f"{min(x, gap):.1f}".removesuffix(".0") + f" of the {_points(gap)}"


def _pct(x: float) -> str:
    return f"{x:.1f}".removesuffix(".0") + "%"


def _held(key: str, people: list[Person]) -> list[str]:
    # A course works by building skill, so skill is never held equal when the course is judged, nor the reverse.
    skip = {"course": ("course", "skill"), "skill": ("course", "skill")}.get(key, (key,))
    present = [COLUMN[k] for k in COLUMN if k not in skip and any(COLUMN[k] in p.has for p in people)]
    return present + (["new"] if any(p.new is not None for p in people) else [])


def _option(req: Request, people: list[Person], key: str, gap: float, said: list[Evidence]) -> Option:
    column, held = COLUMN[key], _held(key, people)
    names = {COLUMN[k]: req.label(k) for k in COLUMN} | {"new": "First six months in the job"}
    out = Option(key=key, label=req.label(key), status="not_tested", why="",
                 said_for=sum(e.cause == key and e.direction == "for" for e in said),
                 said_against=sum(e.cause == key and e.direction == "against" for e in said))
    known = [p for p in people if p.has.get(column) is not None]
    if not known:
        out.why = "Nobody was watched doing it, so nobody knows if they can." if key == "skill" else (
            "The results table does not say who has this." if out.said_for
            else "Not in the results table, and nobody raised it.")
        return out
    c = compare(people, column, held)
    lacking = sum(p.opportunities for p in known if not p.has[column]) / sum(p.opportunities for p in known)
    out.raw_yes, out.raw_no, out.people_yes, out.people_no = c.raw_yes, c.raw_no, c.yes, c.no
    if c.usable:
        out.held_equal = [names[h] for h in held]
        out.like_yes, out.like_no, out.diff = c.like_yes, c.like_no, c.diff
        out.closes, out.low, out.high = c.diff * lacking, c.low * lacking, c.high * lacking
        if c.low > 0 and out.closes >= WORTH_FIXING * gap:
            out.status = "shown"
            out.why = (f"Like for like, {_pct(c.like_yes)} with it and {_pct(c.like_no)} without it. "
                       + (f"{_pct(100 * lacking)} of the work of the {len(known)} people watched is done by those who "
                          "cannot do it." if key == "skill" else f"{_pct(100 * lacking)} of the work is done without it."))
        elif out.high < RULED_OUT * gap:
            out.status = "ruled_out"
            out.why = (f"Like for like, {_pct(c.like_yes)} with it and {_pct(c.like_no)} without it. "
                       f"At best it closes {_of(max(out.high, 0), gap)}.")
        else:
            out.status = "unsettled"
            out.why = (f"It could close anything from {_points(out.low)} to {_points(out.high)}. "
                       "That range is too wide to act on.")
    elif min(c.yes, c.no) >= MIN_SIDE:
        out.status = "tangled"
        blame = max(held, key=lambda h: min((x := compare(people, column, [i for i in held if i != h])).used_yes,
                                            x.used_no))
        out.held_equal = [names[blame]]
        out.why = (f"'{out.label}' and '{names[blame]}' are true of the same people. The {_points(c.raw_yes - c.raw_no)} "
                   "between the two groups cannot be credited to either one.")
    else:
        out.status = "unsettled"
        few = "Everyone has it" if not c.no else "Nobody has it" if not c.yes else f"Only {min(c.yes, c.no)} on one side"
        out.why = f"{few}, so there is nobody to compare with."
    if key == "skill" and out.status in ("unsettled", "tangled"):
        _skill_ceiling(out, known, req.target, gap)
    return out


def _skill_ceiling(out: Option, checked: list[Person], target: float, gap: float) -> None:
    short = {p.person: max(target / 100 * p.opportunities - p.correct, 0) for p in checked}
    below = [p for p in checked if short[p.person] > 0]
    if len(below) < MIN_CHECKED:
        return
    failing = [p for p in below if not p.has["skill_check"]]
    share = sum(short[p.person] for p in failing) / sum(short.values())
    out.ceiling = 100 * share
    if share < RULED_OUT:
        out.status = "ruled_out"
        out.closes, out.low, out.high = 0, 0, share * gap
        out.why = (f"{len(below) - len(failing)} of {len(below)} people below target did it right when watched. "
                   f"The rest account for {_pct(out.ceiling)} of the shortfall, so teaching it can close little more than that.")


def assess(req: Request, settings: Settings | None = None) -> Assessment:
    settings = settings or Settings()
    people = parse(req.csv)
    rate = _rate(people)
    gap = req.target - rate
    found, asks = by_rules(req.notes)
    if req.evidence is not None:
        spoken = flat(req.notes)
        found = [e for e in req.evidence if flat(e.quote) in spoken]
    said = [e for e in found if e.keep]
    checked = [p for p in people if p.has.get("skill_check") is not None]
    failed = sum(not p.has["skill_check"] for p in checked)
    noise = _t95(len(people) - 1) * sqrt(_variance(people)) if len(people) > 1 else 0
    out = Assessment(
        id=req.id, title=req.title, rate=rate, target=req.target, gap=gap, people=len(people), decision="no_gap",
        headline="", reason="", main_cause=None, options=[], next_steps=[], evidence=found, asks=asks,
        asked_hours=req.course_hours, design_hours=0, held=False, reached=0,
        seat_hours_asked=round(req.audience * req.seat_minutes / 60), seat_hours=0, value=0,
        skill_checked=len(checked), skill_failed=failed)
    out.options = [_option(req, people, k, max(gap, 0.01), said) for k in COLUMN]
    if gap <= noise:
        out.headline = "No course. There is no gap to close."
        out.reason = (f"The rate is {_pct(rate)} against a target of {_pct(req.target)}."
                      + (" The shortfall is no larger than chance would give." if gap > 0 else ""))
        out.next_steps = [Step(kind="tell", owner="You", text="Tell the sponsor the target is met. Ask what prompted "
                                                              "the request, in case another measure is the real worry.")]
        return out
    _decide(out, req, settings, people)
    monthly = sum(p.opportunities for p in people) / len(people)
    points = min(sum(o.closes for o in out.options if o.key != "course" and o.status == "shown"), gap)
    out.value = req.audience * monthly * 12 * points / 100 * req.miss_cost
    if out.value:
        out.value_sum = (f"{req.audience:,} people x {_short(monthly)} a month x 12 months x {_points(points)} "
                         f"x ${req.miss_cost:,g} a miss")
    return out


def _decide(out: Assessment, req: Request, settings: Settings, people: list[Person]) -> None:
    skill, course = out.option("skill"), out.option("course")
    work = sorted((o for o in out.options if o.key in WORK_CAUSES and o.status == "shown"), key=lambda o: -o.closes)
    explained = sum(o.closes for o in [*work, skill] if o.status == "shown")
    unmeasured = [o for o in out.options if o.key in WORK_CAUSES and o.status == "not_tested" and o.said_for]
    closed = _of(sum(o.closes for o in work), out.gap)
    fixes = [req.fix(o.key) for o in work]
    aid = settings.job_aid_hours if any(o.key == "guidance" for o in work) else 0
    fix_steps = [Step(kind="build" if o.key == "guidance" else "fix", owner=f.owner,
                      text=f"{f.text}. It closes {_of(o.closes, out.gap)}.")
                 for o, f in zip(work, fixes, strict=True)]
    fail_share = out.skill_failed / out.skill_checked if out.skill_checked else 0
    full = fail_share >= MOST and course.status != "ruled_out"
    build_hours = req.course_hours if full else min(settings.practice_hours, req.course_hours)
    what = "the course" if full else "a practice session"
    who = f"{out.skill_failed} of {out.skill_checked} people watched could not do it"
    build_step = Step(kind="build", owner="Learning team",
                      text=f"Build {what} for the {_pct(100 * fail_share)} who cannot do it yet.")

    if skill.status == "shown" and (work or explained >= EXPLAINED * out.gap or not unmeasured):
        out.reached = round(req.audience * fail_share)
        out.main_cause = work[0].key if work else "skill"
        out.design_hours = build_hours + aid
        if work:
            out.decision, out.held = "fix_then_build", True
            out.headline = f"Not yet. {fixes[0].text} first, then build {what}."
            out.reason = (f"{who}, and '{work[0].label}' closes {_of(work[0].closes, out.gap)} on "
                          "its own. That changes the job, so measure again before anyone designs.")
            out.next_steps = [*fix_steps, build_step]
        elif full:
            out.decision = "build"
            out.headline = "Build the course."
            out.reason = f"{who}. Being able to do it closes {_of(skill.closes, out.gap)}."
            out.next_steps = [build_step]
        else:
            out.decision = "practice"
            out.headline = "Build a practice session, not the course."
            out.reason = f"{who}. " + ("The last course did not change the result, so another one like it will not."
                                       if course.status == "ruled_out" else
                                       "Most people can already do it, so the course would teach what they know.")
            out.next_steps = [build_step]
        # Practice reaches only those who need it; seat time follows the people reached.
        out.seat_hours = round(out.reached * req.seat_minutes / 60)
    elif work:
        out.main_cause, out.design_hours = work[0].key, aid
        out.decision = "job_aid" if all(o.key == "guidance" for o in work) else "fix"
        open_question = skill.status != "ruled_out" and explained < NEARLY_ALL * out.gap
        out.headline = f"Do not build the course{' yet' if open_question else ''}. {fixes[0].text}."
        can = ("People can already do it." if skill.status == "ruled_out" else
               "What is left is too small to need a course." if explained >= NEARLY_ALL * out.gap else
               "Nobody has shown that people cannot do it.")
        if course.status == "ruled_out":
            can = f"Like for like, the last course changed next to nothing. {can}"
        more = "" if len(work) == 1 else f"With {len(work) - 1} more fix{'es' if len(work) > 2 else ''}, "
        out.reason = f"{more}{'that' if more else 'That'} closes {closed}. {can}"
        out.next_steps = list(fix_steps)
    else:
        out.decision = "not_ready"
        helped = f"Like for like, the last course closes {_of(course.closes, out.gap)}"
        if course.status == "shown" and skill.status == "ruled_out":
            out.headline = "Not ready. The results and the watching do not agree."
            out.reason = (f"{helped}, yet people can already do it when watched. Find out what else came with "
                          "the course.")
        elif course.status == "shown" and skill.status != "shown":
            out.headline = "Not ready. The last course helped, but nobody knows who still needs it."
            out.reason = f"{helped}. Watching people first shows if it takes the course or a short practice session."
        elif skill.status == "ruled_out":
            out.headline = "Not the course. The real cause is still open."
            out.reason = "People can already do it, and nothing measured so far explains the gap."
        else:
            tangled = [o for o in out.options if o.status == "tangled"]
            out.headline = "Not ready. Nobody can say yet that a course would help."
            out.reason = (tangled[0].why if tangled else f"{who}, but that explains only "
                          f"{_of(skill.closes, out.gap)}." if skill.status == "shown" else skill.why)

    if skill.status not in ("shown", "ruled_out") and explained < NEARLY_ALL * out.gap:
        drawn = observation_list(people)
        if drawn:
            out.next_steps.append(Step(kind="watch", owner="Team leads", people=drawn, text=(
                f"Watch these {len(drawn)} people do the task once and write down who can. The draw is fixed, so nobody "
                "sends only the people who struggle.")))
    tangled = [o for o in out.options if o.status == "tangled"]
    if tangled:
        o = next((t for t in tangled if t.key != "course"), tangled[0])
        out.next_steps.append(Step(kind="separate", owner="You", text=(
            f"'{o.label}' and '{o.held_equal[0]}' went to the same people. Give 12 people who have neither only one of "
            "them for a month.")))
    for o in unmeasured:
        out.next_steps.append(Step(kind="measure", owner="You", text=(
            f"{o.said_for} statement{'s' if o.said_for > 1 else ''} in the interviews point{'s' if o.said_for == 1 else ''} to "
            f"'{o.label}' being missing. Add the column {COLUMN[o.key]} to the results.")))
    if not out.next_steps:
        out.next_steps.append(Step(kind="measure", owner="You", text=(
            "Ask the people who do the task what gets in the way, then add what they name to the results table.")))


class Item(BaseModel):
    id: str
    hours: int
    fits: bool | None = None
    value_per_hour: float = 0


class Queue(BaseModel):
    assessments: list[Assessment]
    items: list[Item]
    asked: int
    backed: int
    held: int
    capacity: int
    left: int
    seat_hours_saved: int


def queue(requests: list[Request], settings: Settings) -> Queue:
    done = [assess(r, settings) for r in requests]
    items = [Item(id=a.id, hours=a.design_hours, value_per_hour=a.value / a.design_hours if a.design_hours else 0)
             for a in done]
    must = {r.id: r.must_do for r in requests}
    left = settings.capacity_hours
    ready = [i for i, a in zip(items, done, strict=True) if a.design_hours and not a.held]
    for i in sorted(ready, key=lambda i: (not must[i.id], -i.value_per_hour)):
        i.fits = i.hours <= left
        left -= i.hours if i.fits else 0
    return Queue(assessments=done, items=items, asked=sum(a.asked_hours for a in done), backed=sum(i.hours for i in ready),
                 held=sum(a.design_hours for a in done if a.held), capacity=settings.capacity_hours, left=left,
                 seat_hours_saved=sum(a.seat_hours_asked - a.seat_hours for a in done
                                      if a.decision != "not_ready" and not a.held))

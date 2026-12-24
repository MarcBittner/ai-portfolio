"""Puts the log, the team and the roadmap together into one answer: which module leaves next, or why none does."""
from dataclasses import dataclass, field, replace

from pydantic import BaseModel, ConfigDict, Field

from .boundary import Boundary, boundary
from .drill import DESIGNS, drill
from .errors import InputError
from .log import ParsedLog
from .plan import Plan
from .schedule import Fit, Item, finish_weeks, fit, late

GAPS = {
    "module_not_seen": "No statement in this log touches a table of {}. Take a log while it is in use.",
    "job_not_seen": "{} never ran while this log was taken, so nobody knows what it touches. Take a log that covers it.",
    "table_without_owner": "The table {} has no owner. Name the module it belongs to.",
    "procedure": "{} calls a stored procedure, and the log does not show the tables inside it.",
    "untagged": "Statements without a pack tag ({}). Nobody can say which module sent them.",
    "nobody_on_call": "{} has no owning team. A service needs someone who answers for it.",
}


class Choices(BaseModel):
    model_config = ConfigDict(extra="forbid")
    designs: dict[str, str] = Field(default={}, max_length=200)
    owners: dict[str, str] = Field(default={}, max_length=300)
    fixed: dict[str, bool] = Field(default={}, max_length=40)
    engineers: float | None = Field(default=None, ge=0, le=50, allow_inf_nan=False)


@dataclass
class ModuleAdvice:
    name: str
    owner: str
    verdict: str
    reason: str
    weeks: float
    at_least: bool
    lost_days: float
    saves_per_quarter: float
    first_year: float
    fit: Fit
    boundary: Boundary
    gap_notes: list[str] = field(default_factory=list)


@dataclass
class Report:
    next: str | None
    modules: list[ModuleAdvice]
    roadmap: list[dict]
    unowned: list[str]
    warnings: list[str]
    plan: Plan


def number(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".")


def plural(n: float, word: str) -> str:
    return f"{number(n)} {word}{'' if n == 1 else 's'}"


def apply(plan: Plan, choices: Choices) -> Plan:
    plan = plan.model_copy(deep=True)
    owned = plan.owner_of()
    for table, module in choices.owners.items():
        if module not in plan.modules:
            raise InputError("choices", f"There is no module called {module}.")
        if table in owned:
            raise InputError("choices", f"{table} already belongs to {owned[table]}.")
        plan.modules[module].tables.append(table)
    items = {i.name: i for i in plan.roadmap}
    for name, fixed in choices.fixed.items():
        if name not in items:
            raise InputError("choices", f"There is no roadmap item called {name}.")
        items[name].fixed = fixed
    for design in choices.designs.values():
        if design not in DESIGNS:
            raise InputError("choices", f"There is no design called {design}.")
    if choices.engineers is not None:
        plan.team.engineers = choices.engineers
    return plan


def unsafe_reason(b: Boundary) -> str:
    w = next(w for w in b.work if not w.safe)
    runs = drill(w.design, *w.shape)
    bad = [r for r in runs if r.state not in ("whole", "nothing")]
    run = bad[0]
    if run.state == "stale":
        what = "decides on a row that has changed since it was read"
    elif run.state == "twice":
        what = f"writes {' and '.join(w.remote)} twice"
    else:
        what = f"changes {' and '.join(w.remote)} while {' and '.join(w.local)} is rolled back"
    return f"{w.entry} is no longer safe: in {len(bad)} of {len(runs) - 1} failures it {what}."


def no_room_reason(f: Fit, horizon: int) -> str:
    if f.blocked_by:
        pushed = " and ".join(f"pushes {n} {plural(f.slips[n], 'week')} past its fixed date" for n in f.blocked_by)
        behind = f"ends in week {f.harmless_finish}" if f.harmless_finish else "never ends"
        return f"To finish inside {horizon} weeks, it {pushed}. Behind the fixed dates, it {behind}."
    if f.finish is None:
        return "The team has no capacity to finish it."
    return f"Even as the first priority it ends in week {f.finish}, after the {horizon} weeks planned."


def judge(name: str, log: ParsedLog, plan: Plan, designs: dict[str, str], items: list[Item]) -> ModuleAdvice:
    b = boundary(name, log, plan, designs)
    lost = sum(i.days for i in plan.incidents if (i.changed == name) != (i.broke == name))
    saves = round(lost / 5 - plan.rates.run_service, 2)
    first_year = round(4 * saves - b.weeks, 2)
    f = fit(items, Item("\0cut", b.weeks, plan.rates.people, None, False), plan.team, plan.horizon_weeks)
    f = replace(f, finishes={k: v for k, v in f.finishes.items() if k != "\0cut"})
    notes = [GAPS[g.kind].format(g.name) for g in b.gaps]
    # A gap can only add work, so "leave it" and "no room" already hold while the evidence is incomplete.
    if any(not w.safe for w in b.work):
        verdict, reason = "unsafe", unsafe_reason(b)
    elif first_year <= 0:
        verdict = "leave"
        reason = (f"The cut costs {number(b.weeks)} engineer-weeks and gives back {number(max(4 * saves, 0))} "
                  "in the first year.")
    elif not f.fits:
        verdict, reason = "no_room", no_room_reason(f, plan.horizon_weeks)
    elif b.gaps:
        verdict, reason = "gap", notes[0]
    else:
        missed = ", ".join(f"{n} ends {plural(s, 'week')} later than promised" for n, s in f.slips.items())
        verdict, reason = "can", f"Done in week {f.finish}. {missed or 'Every roadmap date holds'}."
    return ModuleAdvice(name, plan.modules[name].owner, verdict, reason, b.weeks, bool(b.gaps), lost, saves,
                        first_year, f, b, notes)


def advise(log: ParsedLog, plan: Plan, choices: Choices) -> Report:
    plan = apply(plan, choices)
    items = [Item(i.name, i.weeks, i.people, i.due, i.fixed) for i in plan.roadmap]
    modules = [judge(name, log, plan, choices.designs, items) for name in plan.modules]
    ready = [m for m in modules if m.verdict == "can"]
    best = max(ready, key=lambda m: (m.first_year, -m.fit.finish), default=None)
    if best:
        best.verdict = "next"
    order = ["next", "can", "unsafe", "no_room", "gap", "leave"]
    modules.sort(key=lambda m: (order.index(m.verdict), -m.first_year))
    before = finish_weeks(items, plan.team)
    roadmap = [{**i.model_dump(), "finish": before[i.name], "late": late(before[i.name], i.due)} for i in plan.roadmap]
    owned = plan.owner_of()
    unowned = sorted({t for tx in log.transactions for s in tx.statements for t in s.sql.tables if t not in owned})
    warnings = list(log.warnings)
    warnings += [f"{r['name']} misses its fixed date even without a cut." for r in roadmap if r["fixed"] and r["late"]]
    return Report(best.name if best else None, modules, roadmap, unowned, warnings, plan)

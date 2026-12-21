from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Milestone:
    id: str
    name: str
    owner: str
    weeks: int
    after: list[str]
    measure: str
    start: int = 0
    end: int = 0
    critical: bool = False
    line: int = 0


@dataclass
class Plan:
    milestones: list[Milestone] = field(default_factory=list)
    problems: list[dict] = field(default_factory=list)
    launch_week: int = 0

    def get(self, mid: str) -> Milestone | None:
        return next((m for m in self.milestones if m.id == mid), None)


def _problem(plan: Plan, line: int, kind: str, text: str) -> None:
    plan.problems.append({"line": line, "kind": kind, "text": text})


def parse(text: str) -> Plan:
    plan = Plan()
    for n, raw in enumerate(text.splitlines(), 1):
        row = raw.strip()
        if not row or row.startswith("#"):
            continue
        cells = [c.strip() for c in row.split("|")]
        if len(cells) != 6:
            _problem(plan, n, "format", f"expected 6 columns (id | milestone | owner | weeks | after | measure), got {len(cells)}")
            continue
        mid, name, owner, weeks, after, measure = cells
        if not weeks.isdigit() or int(weeks) < 1:
            _problem(plan, n, "duration", f"{mid}: duration must be a whole number of weeks, got '{weeks}'")
            continue
        if plan.get(mid):
            _problem(plan, n, "duplicate", f"{mid} appears twice")
            continue
        deps = [] if after in ("", "-") else [d.strip() for d in after.split(",") if d.strip()]
        plan.milestones.append(Milestone(mid, name, owner, int(weeks), deps, measure, line=n))
    return plan


def check(plan: Plan) -> None:
    ids = {m.id for m in plan.milestones}
    for m in plan.milestones:
        if not m.owner:
            _problem(plan, m.line, "no-owner", f"{m.id} {m.name}: no accountable owner")
        if not m.measure:
            _problem(plan, m.line, "no-measure", f"{m.id} {m.name}: no success measure")
        for d in m.after:
            if d not in ids:
                _problem(plan, m.line, "unknown-dependency", f"{m.id} waits on {d}, which is not in the plan")


def schedule(plan: Plan) -> Plan:
    check(plan)
    known = {m.id: m for m in plan.milestones}
    done: dict[str, Milestone] = {}
    pending = list(plan.milestones)
    while pending:
        ready = [m for m in pending if all(d in done or d not in known for d in m.after)]
        if not ready:
            ring = ", ".join(m.id for m in pending)
            _problem(plan, pending[0].line, "cycle", f"circular dependency among {ring}: none of them can start first")
            return plan
        for m in ready:
            m.start = max((done[d].end for d in m.after if d in done), default=0)
            m.end = m.start + m.weeks
            done[m.id] = m
            pending.remove(m)
    plan.launch_week = max((m.end for m in plan.milestones), default=0)
    _mark_critical(plan)
    return plan


def _mark_critical(plan: Plan) -> None:
    by_id = {m.id: m for m in plan.milestones}
    current = [m for m in plan.milestones if m.end == plan.launch_week]
    seen: set[str] = set()
    while current:
        m = current.pop()
        if m.id in seen:
            continue
        seen.add(m.id)
        m.critical = True
        current += [by_id[d] for d in m.after if d in by_id and by_id[d].end == m.start]


def build(text: str) -> Plan:
    return schedule(parse(text))


def as_dict(plan: Plan) -> dict:
    committable = not plan.problems
    return {
        "committable": committable,
        "problems": plan.problems,
        "launch_week": plan.launch_week if committable else None,
        "milestones": [
            {"id": m.id, "name": m.name, "owner": m.owner, "weeks": m.weeks, "after": m.after, "measure": m.measure,
             "start": m.start, "end": m.end, "critical": m.critical}
            for m in plan.milestones
        ],
        "owners": sorted({m.owner for m in plan.milestones if m.owner}),
    }

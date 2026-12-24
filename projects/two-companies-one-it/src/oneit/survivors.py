"""Which system of each function survives, and why."""
from dataclasses import dataclass, field

from .model import KEEP_ALL, System, Workspace

YEARS = 3
CLOSE_CALL = 0.10


@dataclass
class Candidate:
    id: str
    unfit: list[str]
    run_cost: int
    left_on_others: int
    move_cost: int
    people_to_move: int

    @property
    def total(self) -> int:
        return self.run_cost + self.left_on_others + self.move_cost


@dataclass
class Choice:
    function: str
    systems: list[str]
    survivor: str
    recommended: str
    reason: str
    overridden: bool = False
    candidates: list[Candidate] = field(default_factory=list)


def people(ws: Workspace, s: System) -> int:
    """People who really use it: from the sign-in export where it covers the system, else the paid seats."""
    if ws.sign_ins and s.id in ws.sign_ins.systems:
        return ws.sign_ins.systems[s.id].people
    return s.seats


def clinics(ws: Workspace, s: System) -> int:
    if ws.sign_ins and s.id in ws.sign_ins.systems:
        return len(ws.sign_ins.systems[s.id].clinics)
    return s.clinics


def yearly_for_everyone(ws: Workspace, s: System, group: list[System]) -> int:
    if not s.seats:
        return s.annual_cost
    seats = max(s.seats, min(ws.headcount, sum(o.seats for o in group)))
    return round(s.annual_cost * seats / s.seats)


def unfit(s: System) -> list[str]:
    out = []
    if s.patient_data and not s.baa:
        out.append("holds patient data without a signed BAA")
    if not s.mfa:
        out.append("cannot enforce multi-factor sign-in")
    return out


def _candidate(ws: Workspace, s: System, group: list[System]) -> Candidate:
    others = [o for o in group if o is not s]
    hours = sum(o.move_hours + people(ws, o) * ws.minutes_per_person / 60 for o in others if o.status == "live")
    return Candidate(
        id=s.id, unfit=unfit(s), run_cost=yearly_for_everyone(ws, s, group) * YEARS,
        left_on_others=sum(round(o.annual_cost * max(0, (o.contract_end - ws.as_of).days) / 365) for o in others),
        move_cost=round(hours * ws.staff_rate), people_to_move=sum(people(ws, o) for o in others))


def _recommend(ws: Workspace, group: list[System]) -> tuple[str, str, list[Candidate]]:
    names = {s.id: s.name for s in group}
    cands = [_candidate(ws, s, group) for s in group]
    fit = [c for c in cands if not c.unfit]
    pool = sorted(fit or cands, key=lambda c: (c.total, c.id))
    best = pool[0]
    if not fit:
        return best.id, (f"Neither is fit to keep as it is: {names[best.id]} {best.unfit[0]}. "
                         f"It costs less over {YEARS} years, so fix that first."), cands
    if len(pool) == 1:
        others = "; ".join(f"{names[c.id]} {' and '.join(c.unfit)}" for c in cands if c.unfit)
        return best.id, f"The only one fit to keep: {others}.", cands
    near = [c for c in pool if c.total <= best.total * (1 + CLOSE_CALL)]
    easier = min(near, key=lambda c: (c.people_to_move, c.total, c.id))
    if easier is not best:
        return easier.id, (f"Costs are within {CLOSE_CALL:.0%} over {YEARS} years, and keeping it makes "
                           f"{easier.people_to_move} people change instead of {best.people_to_move}."), cands
    return best.id, (f"${pool[1].total - best.total:,} cheaper over {YEARS} years for everyone, counting the move "
                     f"and what is left on the other contract."), cands


def choose(ws: Workspace) -> dict[str, Choice]:
    groups: dict[str, list[System]] = {}
    for s in ws.systems:
        groups.setdefault(s.function.lower(), []).append(s)
    wanted = {k.lower(): v for k, v in ws.decisions.items()}
    out = {}
    for key, members in groups.items():
        label = members[0].function
        in_use = [s for s in members if s.status != "off"]
        ids = [s.id for s in members]
        if len(in_use) < 2:
            left = in_use[0].id if in_use else ""
            reason = "The only one left." if len(members) > 1 else "No second system does this job."
            out[key] = Choice(label, ids, left, left, reason)
            continue
        best, reason, cands = _recommend(ws, in_use)
        pick = wanted.get(key, best)
        if pick != KEEP_ALL and pick not in [s.id for s in in_use]:
            pick = best
        out[key] = Choice(label, ids, pick, best, reason, pick != best, cands)
    return out


def retiring(ws: Workspace, choices: dict[str, Choice]) -> list[System]:
    """Everything that is not the survivor of its function, including what is already off but may still be billed."""
    gone = []
    for s in ws.systems:
        c = choices[s.function.lower()]
        if s.status == "off" or (c.survivor not in (KEEP_ALL, s.id)):
            gone.append(s)
    return gone

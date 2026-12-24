"""What a planner may see at one point of the replay. Everything else stays on this side."""

from dataclasses import dataclass, replace

from .campaign import BadInput, Campaign, Note, Objective, Run


@dataclass(frozen=True)
class Known:
    factors: tuple[str, ...]
    ranges: list[tuple[float, float]]
    objective: Objective
    week: int  # the week that is being planned
    measured: list[Run]  # renamed m01, m02, ... in the order of the replay
    candidates: list[tuple[float, ...]]  # settings only, in the order of the settings
    notes: list[Note]
    withheld: list[Note]


def look(c: Campaign, weeks: list[list[str]], guard: bool = True) -> Known:
    """weeks holds the runs measured so far in this replay, in the team's own names."""
    done = [i for w in weeks for i in w]
    if len(set(done)) != len(done) or any(i not in c.by_id for i in done):
        raise BadInput("The replay names a run that is not in this campaign, or names it twice.")
    week = len(weeks) + 1
    # The team's run number says how late it was made, and late runs are the good ones. So no planner sees it.
    measured = [replace(c.by_id[i], id=f"m{n:02d}", week=0) for n, i in enumerate(done, 1)]
    taken = set(done)
    day = c.decision_day(week)
    early = [n for n in c.notes if n.published < day]
    late = [n for n in c.notes if n.published >= day]
    return Known(c.factors, c.ranges, c.objective, week, measured, sorted(r.settings for r in c.runs if r.id not in taken),
                 early if guard else early + late, late if guard else [])

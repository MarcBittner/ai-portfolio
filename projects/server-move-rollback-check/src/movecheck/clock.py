"""If the move fails after this step, when is the old server back?"""

from pydantic import BaseModel, ConfigDict, Field

Minutes = Field(default=None, ge=0, le=10_000)


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    planned: int = Field(ge=0, le=10_000)
    rehearsed: int | None = Minutes
    undo: str | None = Field(default=None, max_length=200)
    undo_planned: int | None = Minutes
    undo_rehearsed: int | None = Minutes
    dns_ttl_seconds: int | None = Field(default=None, ge=0, le=604_800)
    decision: bool = False

    def minutes(self, rehearsed=True) -> int:
        return self.rehearsed if rehearsed and self.rehearsed is not None else self.planned

    def undo_minutes(self, rehearsed=True) -> int | None:
        if rehearsed and self.undo_rehearsed is not None:
            return self.undo_rehearsed
        return self.undo_planned if self.undo_planned is not None else self.undo_rehearsed


class Undo(BaseModel):
    name: str
    start: int
    end: int
    wait: bool = False


class Timed(BaseModel):
    name: str
    start: int
    end: int
    decision: bool
    one_way: bool
    back_at: int | None
    undo: list[Undo]


class Clock(BaseModel):
    steps: list[Timed]
    window: int
    decision: Timed | None
    one_way: str | None
    spare: int | None
    guesses: list[str]


def _way_back(steps: list[Step], start: int, rehearsed: bool) -> tuple[int | None, list[Undo]]:
    """Undo steps run one after the other, last first. A DNS cache expires beside them."""
    if any(s.undo_minutes(rehearsed) is None for s in steps):
        return None, []
    at, back, undo = start, start, []
    for step in reversed(steps):
        minutes = step.undo_minutes(rehearsed)
        label = step.undo or step.name
        if minutes:
            undo.append(Undo(name=label, start=at, end=at + minutes))
            at += minutes
        if step.dns_ttl_seconds:
            cached = -(-step.dns_ttl_seconds // 60)
            undo.append(Undo(name=label, start=at, end=at + cached, wait=True))
            back = max(back, at + cached)
    return max(back, at), undo


def run(steps: list[Step], window: int, rehearsed: bool = True) -> Clock:
    timed, at = [], 0
    for index, step in enumerate(steps):
        end = at + step.minutes(rehearsed)
        back_at, undo = _way_back(steps[: index + 1], end, rehearsed)
        timed.append(Timed(name=step.name, start=at, end=end, decision=step.decision,
                           one_way=step.undo_minutes() is None, back_at=back_at, undo=undo))
        at = end
    decision = next((t for t in timed if t.decision), None)
    guesses = []
    for step in steps:
        if step.rehearsed is None and step.planned:
            guesses.append(step.name)
        if step.undo_rehearsed is None and step.undo_planned:
            guesses.append(f"{step.name} (undo)")
    return Clock(
        steps=timed, window=window, decision=decision, guesses=guesses,
        one_way=next((t.name for t in timed if t.one_way), None),
        spare=window - decision.back_at if decision and decision.back_at is not None else None,
    )

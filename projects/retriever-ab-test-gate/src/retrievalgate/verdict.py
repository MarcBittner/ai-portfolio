"""Does a run get the A/B slot? The interval of its replayed lift decides, not the guess in the middle."""
import math
from dataclasses import dataclass

from .estimate import Estimate, Z

LONGEST = 365


@dataclass(frozen=True)
class Verdict:
    answer: str  # test, stop or wait
    lift: Estimate | None
    days_needed: int | None = None


def decide(lift: Estimate | None, days: float, smallest: float, harm: float) -> Verdict:
    if lift is None:
        return Verdict("wait", None)
    if lift.high < smallest:
        return Verdict("stop", lift)
    if lift.value >= smallest and lift.low > -harm:
        return Verdict("test", lift)
    gap = lift.value + harm if lift.value >= smallest else smallest - lift.value
    # The interval shrinks with the square root of the log.
    need = days * (Z * lift.error / gap) ** 2 if gap > 0 else math.inf
    return Verdict("wait", lift, math.ceil(need - 1e-6) if need <= LONGEST else None)


def pick(verdicts: dict[str, Verdict]) -> str | None:
    ready = {k: v for k, v in verdicts.items() if v.answer == "test"}
    return max(ready, key=lambda k: ready[k].lift.low) if ready else None

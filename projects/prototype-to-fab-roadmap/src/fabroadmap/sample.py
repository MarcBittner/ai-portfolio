"""The invented team and its quarter, kept as the same three tables a visitor can paste."""
from functools import lru_cache
from pathlib import Path

from .plan import Plan
from .tables import read

HERE = Path(__file__).parent / "sample"
FREEZES = [6, 12]


@lru_cache
def _sample() -> Plan:
    return read(*((HERE / f"{n}.txt").read_text("utf8") for n in ("roadmap", "team", "history")), FREEZES)


def sample_plan() -> Plan:
    return _sample().model_copy(deep=True)

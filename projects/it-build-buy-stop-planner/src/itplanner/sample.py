"""The invented company: about 340 people who help clients with benefit claims, and a ten-person IT team."""
from importlib.resources import files

from .model import Inputs
from .table import read_items

CSV = files("itplanner").joinpath("sample.csv").read_text(encoding="utf-8")


def inputs() -> Inputs:
    people = [("Systems", "systems", 4), ("Support", "support", 3), ("Security", "security", 1), ("Data", "data", 2)]
    return Inputs(
        people=[{"name": f"{name} {n}" if count > 1 else name, "skill": skill, "hours": 130}
                for name, skill, count in people for n in range(1, count + 1)],
        load={
            "systems": {"base": 190, "per_hire": 2, "per_head": 0.3},
            "support": {"base": 40, "per_hire": 5, "per_head": 0.6},
            "security": {"base": 38, "per_hire": 1, "per_head": 0},
            "data": {"base": 80, "per_hire": 0, "per_head": 0},
        },
        headcount=340, hires=12, budget=150_000, staff_rate=32, it_rate=55, items=read_items(CSV),
    )

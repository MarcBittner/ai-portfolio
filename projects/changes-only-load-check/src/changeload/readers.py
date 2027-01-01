"""Who reads, and the one rule that says which rows they may see."""

from .data import PLANTS, STAGES

READERS = {
    "firm": {"label": "Whole firm", "plants": PLANTS, "stages": STAGES,
             "sees": "every plant, every order"},
    "plant": {"label": "Plant manager, River Plant", "plants": ["River Plant"], "stages": STAGES,
              "sees": "orders of River Plant only"},
    "finance": {"label": "Finance reader", "plants": PLANTS, "stages": ["invoiced"],
                "sees": "invoiced orders only, in every plant"},
}


def may_see(reader: dict, row: dict) -> bool:
    return row["plant"] in reader["plants"] and row["stage"] in reader["stages"]


def visible(reader: dict, rows: list[dict]) -> list[dict]:
    """Applied to rows before anything is counted or added up."""
    return [row for row in rows if may_see(reader, row)]


def sees_everything(reader: dict) -> bool:
    return set(reader["plants"]) >= set(PLANTS) and set(reader["stages"]) >= set(STAGES)

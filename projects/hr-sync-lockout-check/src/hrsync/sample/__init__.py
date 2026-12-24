from pathlib import Path

HERE = Path(__file__).parent
DAY = "2026-12-07"


def load() -> dict:
    """An invented company on the Monday it wants to switch its HR sync on."""
    return {"day": DAY} | {k: (HERE / f"{k}.csv").read_text(encoding="utf-8") for k in ("hr", "directory", "tickets")}

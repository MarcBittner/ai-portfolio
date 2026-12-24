"""The invented team. Its dates are kept as `@2wed` (Wednesday of week 2), so the sample always starts this week."""
import re
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent / "sample"
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri")


def monday(today: date) -> date:
    """This week's Monday. At the weekend, the Monday that comes next."""
    return today + timedelta(days=(7 if today.weekday() > 4 else 0) - today.weekday())


def sample(starts_on: date) -> dict[str, str]:
    def day(m: re.Match) -> str:
        return (starts_on + timedelta(weeks=int(m[1]) - 1, days=WEEKDAYS.index(m[2]))).isoformat()

    tables = {t: re.sub(r"@([1-4])(mon|tue|wed|thu|fri)", day, (HERE / f"{t}.csv").read_text())
              for t in ("people", "colleges", "work")}
    return {"starts_on": starts_on.isoformat(), **tables}

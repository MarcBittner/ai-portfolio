"""The invented team. Its dates are kept as `@2wed` (Wednesday of week 2), so the sample starts on the coming Monday."""
import re
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent / "sample"
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri")


def monday(today: date) -> date:
    """Today if it is a Monday, else the next one, so that no date to call or deliver has already passed."""
    return today + timedelta(days=-today.weekday() % 7)


def sample(starts_on: date) -> dict[str, str]:
    def day(m: re.Match) -> str:
        return (starts_on + timedelta(weeks=int(m[1]) - 1, days=WEEKDAYS.index(m[2]))).isoformat()

    tables = {t: re.sub(r"@([1-4])(mon|tue|wed|thu|fri)", day, (HERE / f"{t}.csv").read_text())
              for t in ("people", "colleges", "work")}
    return {"starts_on": starts_on.isoformat(), **tables}

from datetime import datetime
from pathlib import Path

SQL = (Path(__file__).parent / "question.sql").read_text()


def classify(con, *, gauge: str, home_stand: str, since: datetime, last_good: datetime, low: float,
             uncertainty: float, join: str = "gauge") -> list[dict]:
    cur = con.execute(SQL, {
        "gauge": gauge, "home_stand": home_stand, "since": since, "last_good": last_good,
        "low": low, "uncertainty": uncertainty, "by_stand": join == "stand",
    })
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row, strict=True)) for row in cur.fetchall()]

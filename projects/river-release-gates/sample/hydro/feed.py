import csv
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def load_gauges() -> dict[str, dict]:
    with (DATA / "gauges.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    return {
        row["gauge"]: {
            "river": row["river"],
            "thresholds": {k: float(row[k]) for k in ("action", "minor", "moderate", "major")},
        }
        for row in rows
    }


def load_observations() -> dict[str, list[tuple[float, float]]]:
    out: dict[str, list[tuple[float, float]]] = {}
    with (DATA / "observations.csv").open(newline="") as handle:
        for row in csv.DictReader(handle):
            out.setdefault(row["gauge"], []).append((float(row["stage_ft"]), float(row["rain_in"])))
    return out

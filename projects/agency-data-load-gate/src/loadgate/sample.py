"""Invented inspection deliveries. Seeded, so every run shows the same numbers."""

import sqlite3

import numpy as np
import pandas as pd

DELIVERIES = {
    "march": "March delivery",
    "april": "April delivery (vendor renamed two columns)",
    "may": "May delivery (bad values)",
}
MONTH = {"march": "2026-03", "april": "2026-04", "may": "2026-05"}
RENAMES = {"facility_id": "site_ref", "violations": "viol_count"}
COUNTIES = ["Alder", "Birch", "Cedar", "Dogwood"]
TYPES = ["water treatment", "food processing", "care home", "laboratory"]


def registry() -> sqlite3.Connection:
    """The relational source the delivery is joined to."""
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE facility (facility_id TEXT PRIMARY KEY, name TEXT, county TEXT, kind TEXT, capacity INTEGER, active INTEGER)")
    rows = [
        (f"F{n:03d}", f"{COUNTIES[n % 4]} {TYPES[(n // 4) % 4].title()} {n}", COUNTIES[n % 4], TYPES[(n // 4) % 4], 40 + (n * 37) % 260, 0 if n == 24 else 1)
        for n in range(1, 25)
    ]
    db.executemany("INSERT INTO facility VALUES (?,?,?,?,?,?)", rows)
    return db


def delivery(key: str) -> pd.DataFrame:
    """The inspection file exactly as received: every column is text."""
    rng = np.random.default_rng(list(DELIVERIES).index(key) + 7)
    month = MONTH[key]
    rows = []
    for i in range(1, 121):
        rows.append(
            {
                "inspection_id": f"I{month[5:]}-{i:04d}",
                "facility_id": f"F{int(rng.integers(1, 24)):03d}",
                "inspected_on": f"{month}-{int(rng.integers(1, 29)):02d}",
                "score": str(int(rng.integers(55, 101))),
                "violations": str(int(rng.poisson(1.4))),
            }
        )
    frame = pd.DataFrame(rows)
    frame.loc[4, "score"] = ""
    frame.loc[17, "facility_id"] = "F999"
    frame.loc[33, "inspection_id"] = frame.loc[32, "inspection_id"]
    if key == "may":
        for row, value in zip(range(40, 52), ["140", "-5", "N/A", "pass", "101", "999", "", "-1", "A", "250", "??", "120"], strict=True):
            frame.loc[row, "score"] = value
        frame.loc[60, "inspected_on"] = "2026-13-02"
        frame.loc[61, "inspected_on"] = "05/07/26"
        frame.loc[62, "facility_id"] = "F024"
    if key == "april":
        frame = frame.rename(columns=RENAMES)
    return frame


def notes(key: str) -> list[dict[str, str]]:
    """Free-text inspector notes, the unstructured half of the delivery."""
    frame = delivery(key).rename(columns={v: k for k, v in RENAMES.items()})
    texts = [
        "Walk-in cooler above limit at 47 F. Follow up within 14 days. Contact J. Ortiz 555-201-4418.",
        "Chlorine log has a three day gap. Corrected on site. Questions to m.reyes@example.org.",
        "Fire exit blocked by pallets. Follow-up required within 7 days.",
        "No issues observed. Staff training records complete.",
        "Sample labels missing on two vials. Follow up within 30 days. Call 555-340-0912.",
        "Hand wash station out of soap. Corrected on site.",
    ]
    return [
        {"inspection_id": frame.loc[n * 9, "inspection_id"], "facility_id": frame.loc[n * 9, "facility_id"], "text": text}
        for n, text in enumerate(texts)
    ]

# /// script
# requires-python = ">=3.11"
# dependencies = ["deltalake>=1.7", "pyarrow>=17"]
# ///
"""Open the lake from Python and ask the same question as the app: which run was known at this moment?

    uv run tools/read_lake.py /path/to/lake/forecasts 2026-03-03T09:00Z 2026-03-04T09:00Z 42
"""

import sys
from datetime import datetime

import pyarrow.compute as pc
from deltalake import DeltaTable


def known(path: str, as_of: datetime, valid: datetime, cell: int) -> dict:
    rows = DeltaTable(path).to_pyarrow_table(filters=[("cell_id", "=", cell), ("received_at", "<=", as_of)], engine="datafusion")
    lead = pc.hours_between(rows["init_time"], valid)
    rows = rows.filter(pc.equal(rows["lead_hours"], pc.cast(lead, "int32")))
    newest = [("init_time", "descending"), ("received_at", "descending"), ("revision", "descending")]
    return rows.sort_by(newest).slice(0, 1).to_pylist()[0]


if __name__ == "__main__":
    path, as_of, valid, cell = sys.argv[1:]
    row = known(path, datetime.fromisoformat(as_of), datetime.fromisoformat(valid), int(cell))
    print(f"run {row['init_time']:%d %b %HZ}, version {row['revision']}, received {row['received_at']:%d %b %H:%M}Z, "
          f"wind {row['wind_speed_80m']:.2f} m/s")

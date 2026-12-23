"""Writes the matched pings twice as Parquet and runs the same street query on both."""
import tempfile
import time
from functools import lru_cache
from pathlib import Path

import pyarrow as pa
import pyarrow.dataset as ds
import pyarrow.parquet as pq

from . import data, pipeline

FIXED = {"phone-08": "local_time", "car-07": "kmh", "fleet-09": "dedupe"}
COLUMNS = ["segment_id", "ts", "mph", "device_id"]


@lru_cache(maxsize=1)
def layouts() -> tuple[Path, Path]:
    df = pipeline.clean(data.raw_pings(), FIXED)
    df = df[df.segment_id.notna()].copy()
    df["hour"] = df.ts.dt.hour
    df["minute"] = df.ts.dt.minute
    root = Path(tempfile.mkdtemp(prefix="roadfeed-"))
    arrived, laid_out = root / "as-delivered", root / "by-hour"
    arrived.mkdir()
    for (feed, hour, minute), g in df.groupby(["feed", "hour", "minute"]):
        table = pa.Table.from_pandas(g[[*COLUMNS, "hour"]], preserve_index=False)
        pq.write_table(table, arrived / f"{feed}-{hour:02d}{minute:02d}.parquet")
    for hour, g in df.groupby("hour"):
        part = laid_out / f"hour={hour}"
        part.mkdir(parents=True)
        table = pa.Table.from_pandas(g.sort_values(["segment_id", "ts"])[COLUMNS], preserve_index=False)
        pq.write_table(table, part / "part-0.parquet")
    return arrived, laid_out


def query(segment_id: str, hour: int) -> list[dict]:
    where = (ds.field("segment_id") == segment_id) & (ds.field("hour") == hour)
    out = []
    for name, root in zip(("One file per feed per minute, as delivered", "Partitioned by hour, sorted by segment"),
                          layouts()):
        started = time.perf_counter()
        dataset = ds.dataset(root, format="parquet", partitioning="hive")
        files = list(dataset.get_fragments(filter=where))
        rows = dataset.to_table(columns=["mph"], filter=where).num_rows
        out.append(
            {
                "layout": name,
                "files_opened": len(files),
                "bytes_in_those_files": sum(Path(f.path).stat().st_size for f in files),
                "rows": rows,
                "ms": round((time.perf_counter() - started) * 1000, 1),
            }
        )
    return out

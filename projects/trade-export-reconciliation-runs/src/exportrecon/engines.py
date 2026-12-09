"""The same reconciliation written twice. A run is only trusted when pandas and
Polars return identical breaks."""

from __future__ import annotations

import pandas as pd
import polars as pl

from .ops import FIELDS, OPS

PRICE_TOL = 0.005


def clean(rows: list[dict], mapping: dict) -> dict[str, list]:
    cols = {f: [OPS[mapping[f]["op"]](r[mapping[f]["column"]]) for r in rows] for f in FIELDS}
    keep = [i for i in range(len(rows)) if all(cols[f][i] is not None for f in FIELDS)]
    return {f: [cols[f][i] for i in keep] for f in FIELDS}


COMPARED = ("trade_date", "symbol", "side", "quantity", "price")


def with_pandas(a: dict, b: dict) -> list[tuple]:
    left, right = pd.DataFrame(a), pd.DataFrame(b)
    out: list[tuple] = []
    for name, df in (("blotter", left), ("broker", right)):
        for tid in df.loc[df.duplicated("trade_id"), "trade_id"].unique():
            out.append((tid, "duplicate", name, ""))
    m = left.drop_duplicates("trade_id").merge(
        right.drop_duplicates("trade_id"), on="trade_id", how="outer",
        suffixes=("_a", "_b"), indicator=True)
    for side, kind in (("left_only", "missing_in_broker"), ("right_only", "missing_in_blotter")):
        out += [(t, kind, "", "") for t in m.loc[m["_merge"] == side, "trade_id"]]
    both = m[m["_merge"] == "both"]
    for f in COMPARED:
        x, y = both[f + "_a"], both[f + "_b"]
        diff = (x - y).abs() > PRICE_TOL if f in ("quantity", "price") else x != y
        out += [(t, f, _text(i), _text(j))
                for t, i, j in zip(both.loc[diff, "trade_id"], x[diff], y[diff], strict=True)]
    return sorted(out)


def with_polars(a: dict, b: dict) -> list[tuple]:
    left, right = pl.DataFrame(a), pl.DataFrame(b)
    out: list[tuple] = []
    for name, df in (("blotter", left), ("broker", right)):
        for tid in df.filter(~pl.col("trade_id").is_first_distinct())["trade_id"].unique():
            out.append((tid, "duplicate", name, ""))
    m = left.unique("trade_id", keep="first", maintain_order=True).join(
        right.unique("trade_id", keep="first", maintain_order=True)
        .rename({f: f + "_b" for f in COMPARED}).with_columns(pl.lit(True).alias("in_b")),
        on="trade_id", how="full", coalesce=True)
    only_a = m.filter(pl.col("in_b").is_null())
    only_b = m.filter(pl.col("symbol").is_null())
    out += [(t, "missing_in_broker", "", "") for t in only_a["trade_id"]]
    out += [(t, "missing_in_blotter", "", "") for t in only_b["trade_id"]]
    both = m.filter(pl.col("in_b").is_not_null() & pl.col("symbol").is_not_null())
    for f in COMPARED:
        x, y = pl.col(f), pl.col(f + "_b")
        diff = (x - y).abs() > PRICE_TOL if f in ("quantity", "price") else x != y
        for t, i, j in both.filter(diff).select("trade_id", f, f + "_b").iter_rows():
            out.append((t, f, _text(i), _text(j)))
    return sorted(out)


def _text(v) -> str:
    return f"{v:.2f}" if isinstance(v, float) else str(v)

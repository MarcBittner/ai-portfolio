"""Reads a team's own scored wafers. Each refusal names the line and what to change."""
import csv
import io
import math

import pandas as pd

COLUMNS = ["run", "site", "chamber", "lot", "started", "in_training", "fault", "notebook_score", "product_score",
           "limits_alarm"]
MAX_ROWS = 20_000
MAX_SITES = 12
MAX_CHAMBERS = 200
YES, NO = {"1", "true", "yes"}, {"0", "false", "no"}


class BadFile(ValueError):
    pass


def _flag(value: str, column: str, line: int, blank_ok: bool = False) -> bool | None:
    low = value.lower()
    if low in YES or low in NO:
        return low in YES
    if blank_ok and not low:
        return None
    raise BadFile(f'Line {line}: {column} is "{value[:30]}". Use 1 or 0{", or leave it empty if nobody checked" * blank_ok}.')


def _score(value: str, column: str, line: int, blank_ok: bool = False) -> float | None:
    if blank_ok and not value:
        return None
    try:
        number = float(value)
    except ValueError:
        number = math.nan
    if not 0 <= number <= 1:
        raise BadFile(f'Line {line}: {column} is "{value[:30]}". Use a number from 0 to 1, with a point.')
    return number


def read(text: str) -> pd.DataFrame:
    text = text.lstrip("\ufeff").strip("\r\n")
    if not text.strip():
        raise BadFile("The file is empty.")
    header = text.splitlines()[0]
    reader = csv.reader(io.StringIO(text), delimiter=";" if header.count(";") > header.count(",") else ",")
    rows, seen = [], set()
    try:
        names = [c.strip().lower() for c in next(reader)]
        absent = [c for c in COLUMNS if c not in names]
        if absent:
            raise BadFile(f"Missing columns: {', '.join(absent)}. Download the sample file to see the layout.")
        for cells in reader:
            line = reader.line_num
            if not any(c.strip() for c in cells):
                continue
            if len(cells) != len(names):
                raise BadFile(f"Line {line}: {len(cells)} values, but the first line has {len(names)} columns.")
            if len(rows) == MAX_ROWS:
                raise BadFile(f"More than {MAX_ROWS:,} wafers. Send fewer weeks or fewer sites.")
            r = {k: v.strip() for k, v in zip(names, cells)}
            for c in ("run", "site", "chamber", "lot", "started"):
                if not r[c] or len(r[c]) > 60:
                    raise BadFile(f"Line {line}: {c} is {'empty' if not r[c] else 'longer than 60 letters'}.")
            key = (r["site"], r["run"])
            if key in seen:
                raise BadFile(f'Line {line}: wafer "{r["run"]}" is in the file twice for {r["site"]}.')
            seen.add(key)
            rows.append({**{c: r[c] for c in ("run", "site", "chamber", "lot", "started")}, "line": line,
                         "in_training": _flag(r["in_training"], "in_training", line),
                         "fault": _flag(r["fault"], "fault", line, blank_ok=True),
                         "notebook_score": _score(r["notebook_score"], "notebook_score", line),
                         "product_score": _score(r["product_score"], "product_score", line, blank_ok=True),
                         "limits_alarm": _flag(r["limits_alarm"], "limits_alarm", line)})
    except csv.Error as e:
        raise BadFile(f"Line {reader.line_num}: this is not a readable CSV file.") from e
    if not rows:
        raise BadFile("The file has a first line but no wafers.")
    frame = pd.DataFrame(rows)
    frame["fault"] = frame["fault"].astype(object)
    frame["product_score"] = frame["product_score"].astype(float)
    when = pd.to_datetime(frame["started"], errors="coerce", utc=True, format="ISO8601")
    if when.isna().any():
        bad = frame[when.isna()].iloc[0]
        raise BadFile(f'Line {bad["line"]}: started is "{bad["started"][:30]}". Write it like 2026-08-03 14:05.')
    frame["started"] = when
    if frame["site"].nunique() > MAX_SITES:
        raise BadFile(f"More than {MAX_SITES} sites in one file.")
    if frame["chamber"].nunique() > MAX_CHAMBERS:
        raise BadFile(f"More than {MAX_CHAMBERS} chambers in one file.")
    return frame.drop(columns="line")


def write(rows: pd.DataFrame) -> str:
    out = rows[COLUMNS].copy()
    for c in ("in_training", "fault", "limits_alarm"):
        out[c] = out[c].astype(int)
    out["started"] = out["started"].dt.strftime("%Y-%m-%d %H:%M")
    return out.to_csv(index=False, float_format="%.4f", lineterminator="\n")

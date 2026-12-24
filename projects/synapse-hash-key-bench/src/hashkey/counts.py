"""Spread of a key column from counts that a reader pastes from their own pool."""
from __future__ import annotations

import re

import duckdb
import numpy as np

from .model import DISTRIBUTIONS, ReaderError
from .warehouse import SPOT

MAX_KEYS = 20_000


def spread_of_counts(text: str, total: int | None = None) -> dict:
    """`total` is the size of the whole table; rows of keys that were not pasted are taken as evenly spread."""
    found: dict[str, int] = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or (number == 1 and not re.search(r"\d\s*$", line)):
            continue
        parts = re.split(r"[\t;,]", line.strip())
        # 1,234,567 pasted from a grid with tabs is one number.
        key, amount = ("\t".join(parts[:-1]), parts[-1]) if "\t" not in line else line.strip().rsplit("\t", 1)
        amount = re.sub(r"[ ,_]", "", amount)
        if not key.strip() or not amount.isdigit():
            raise ReaderError(f"Line {number}: write a key, a comma or tab, and a whole number of rows.")
        if len(amount) > 13:
            raise ReaderError(f"Line {number}: {amount} rows is more than this can count.")
        found[key.strip()] = found.get(key.strip(), 0) + int(amount)
        if len(found) > MAX_KEYS:
            raise ReaderError(f"At most {MAX_KEYS:,} keys. Take the largest: ORDER BY COUNT_BIG(*) DESC.")
    keys, counts = list(found), list(found.values())
    if len(keys) < 2:
        raise ReaderError("Paste at least two lines with different keys: a key and its number of rows.")
    if not sum(counts):
        raise ReaderError("All counts are zero.")
    pasted = sum(counts)
    if total is not None and total < pasted:
        raise ReaderError(f"The pasted keys have {pasted:,} rows, more than the {total:,} of the whole table.")
    other = (total or pasted) - pasted
    con = duckdb.connect(config={"threads": 1})
    places = con.execute(f"SELECT {SPOT.format('k')} FROM (SELECT unnest(?) AS k)", [keys]).fetchall()
    con.close()
    rows = np.full(DISTRIBUTIONS, other / DISTRIBUTIONS)
    for (d,), n in zip(places, counts, strict=True):
        rows[d] += n
    hot = int(rows.argmax())
    n, value = max((n, k) for (d,), n, k in zip(places, counts, keys, strict=True) if d == hot)
    even = (pasted + other) / DISTRIBUTIONS
    skew = float(rows.max() / even)
    floor = max(counts) / even
    return {"rows": rows.tolist(), "hot": hot, "value": value, "value_rows": n, "skew": skew, "keys": len(keys),
            "empty": int((rows == 0).sum()), "largest_key_skew": floor, "other_rows": other}

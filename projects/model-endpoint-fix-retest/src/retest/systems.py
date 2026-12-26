"""The systems under test: two invented ones, or a table the visitor pastes."""
import csv
import io
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression

Kind = Literal["line", "forest"]
MIN_ROWS, MAX_ROWS, MAX_FIELDS = 120, 3000, 15


class BadTable(ValueError):
    pass


@dataclass(frozen=True)
class System:
    fields: tuple[str, ...]
    x: np.ndarray  # standard units; the first half trained the model, the second half never met it
    y: np.ndarray
    kind: Kind


def _halves(x, y, fields, kind) -> System:
    sd, spread = x.std(axis=0), np.ptp(x, axis=0)  # the deviation of a constant 0.1 is not exactly 0, its spread is
    if (spread == 0).any():
        raise BadTable(f"The column \"{fields[int(np.argmin(spread))]}\" has the same value in each row. Leave it out.")
    order = np.random.default_rng(0).permutation(len(x))
    x, y = ((x - x.mean(axis=0)) / sd)[order], y[order]
    half = len(x) // 2
    if len(set(y[:half])) < 2 or len(set(y[half:])) < 2:
        raise BadTable("The last column needs both 0 and 1, and more than a handful of each.")
    return System(tuple(fields), x, y, kind)


@lru_cache(4)
def sample(name: str) -> System:
    if name == "loans":
        rng = np.random.default_rng(41)
        x = rng.normal(size=(1200, 8))
        g = x @ np.array([1.3, -1.6, 0.8, -0.5, 0.4, -0.9, 0.2, 0.6]) + 0.4
        fields = ("income", "debt ratio", "years employed", "late payments", "savings", "open loans", "age of account", "deposit")
        return _halves(x, (rng.random(1200) < 1 / (1 + np.exp(-g))).astype(int), fields, "line")
    rng = np.random.default_rng(12)
    x = rng.normal(size=(700, 10))
    g = 1.1 * x[:, 0] - 0.9 * x[:, 1] + 0.8 * x[:, 2] * (x[:, 3] > 0) + 0.5 * x[:, 4]
    fields = ("age", "kidney function", "earlier stays", "days in hospital", "blood sugar", "blood pressure", "weight", "heart rate", "sodium", "drugs taken")
    return _halves(x, (rng.random(700) < 1 / (1 + np.exp(-g))).astype(int), fields, "forest")


def pasted(text: str, kind: Kind) -> System:
    text = text.strip("\ufeff\r\n ")
    if not text:
        raise BadTable("The table is empty.")
    try:
        rows = [r for r in csv.reader(io.StringIO(text), delimiter="\t" if "\t" in text.split("\n", 1)[0] else ",") if any(c.strip() for c in r)]
    except csv.Error as e:
        raise BadTable("The text cannot be read as CSV.") from e
    if not rows:
        raise BadTable("The table is empty.")
    head = [h.strip()[:40] or f"column {i + 1}" for i, h in enumerate(rows[0])]
    if not 3 <= len(head) <= MAX_FIELDS + 1:
        raise BadTable(f"The table has {len(head)} columns. It needs 2 to {MAX_FIELDS} number columns and the outcome (0 or 1) last.")
    if not MIN_ROWS <= len(rows) - 1 <= MAX_ROWS:
        raise BadTable(f"The table has {len(rows) - 1} rows below the head. It needs {MIN_ROWS} to {MAX_ROWS}.")
    out = np.empty((len(rows) - 1, len(head)))
    for n, r in enumerate(rows[1:], 2):
        if len(r) != len(head):
            raise BadTable(f"Row {n} has {len(r)} cells, the head has {len(head)}.")
        for c, cell in enumerate(r):
            try:
                out[n - 2, c] = float(cell)
            except ValueError:
                raise BadTable(f"Row {n}, column \"{head[c]}\": \"{cell[:30]}\" is not a number.") from None
            if not abs(out[n - 2, c]) < 1e12:
                raise BadTable(f"Row {n}, column \"{head[c]}\": \"{cell[:30]}\" is not a usable number.")
    y = out[:, -1]
    bad = np.flatnonzero((y != 0) & (y != 1))
    if len(bad):
        raise BadTable(f"Row {bad[0] + 2}: the last column must be 0 or 1, not {y[bad[0]]:g}.")
    return _halves(out[:, :-1], y.astype(int), head[:-1], kind)


def train(s: System, careful: bool):
    """Careful training keeps the model from learning single rows by heart."""
    half = len(s.x) // 2
    if s.kind == "line":
        model = LogisticRegression(C=.02 if careful else 1.0, max_iter=500)
    else:
        model = RandomForestClassifier(60, min_samples_leaf=max(10, half // 14) if careful else 1, random_state=5)
    return model.fit(s.x[:half], s.y[:half])

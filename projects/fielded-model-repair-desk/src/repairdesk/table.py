"""The same bench on the reader's own numbers: one table the model learned from, one from the field."""
import csv
import io
import math
from collections import Counter

import numpy as np

from . import rules
from .bench import Base, attempt, column_level
from .sites import alarm, as_dict, lock

MAX_ROWS, MAX_COLUMNS, MAX_CLASSES, MIN_HOME = 2000, 40, 12, 60
ALPHA = rules.FAMILY_ALPHA / len(rules.REPAIRS)


class TableError(ValueError):
    pass


def read(text: str, what: str, need_labels: bool) -> tuple[list[str], np.ndarray, list[str]]:
    try:
        rows = list(csv.reader(io.StringIO(text.strip().lstrip("\ufeff"))))
    except csv.Error as e:
        raise TableError(f"{what}: this is not readable as CSV ({e}).") from e
    if len(rows) < 2:
        raise TableError(f"{what}: paste a header line and at least one row.")
    head = [h.strip() for h in rows[0]]
    if len(set(head)) != len(head):
        raise TableError(f"{what}: two columns have the same name.")
    if "label" not in head:
        raise TableError(f"{what}: there is no column named label.")
    if len(rows) - 1 > MAX_ROWS:
        raise TableError(f"{what}: at most {MAX_ROWS} rows. This has {len(rows) - 1}.")
    columns = [h for h in head if h != "label"]
    if not 1 <= len(columns) <= MAX_COLUMNS:
        raise TableError(f"{what}: between 1 and {MAX_COLUMNS} number columns are needed beside label.")
    at = head.index("label")
    values, labels = [], []
    for line, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != len(head):
            raise TableError(f"{what}, line {line}: {len(row)} cells, but the header has {len(head)}.")
        label = row[at].strip()
        if need_labels and not label:
            raise TableError(f"{what}, line {line}: the label is empty. Training rows all need one.")
        numbers = []
        for name, cell in zip(head, row, strict=True):
            if name == "label":
                continue
            try:
                number = float(cell)
            except ValueError:
                number = math.nan
            if not math.isfinite(number) or abs(number) > 1e12:
                raise TableError(f"{what}, line {line}: {name} is not a usable number.")
            numbers.append(number)
        values.append(numbers)
        labels.append(label)
    if not values:
        raise TableError(f"{what}: every row is empty.")
    return columns, np.array(values, float), labels


def run(home_csv: str, field_csv: str, floor: float, home_tol: float) -> dict:
    with lock:  # one reader's tables in memory at a time
        return _run(home_csv, field_csv, floor, home_tol)


def _run(home_csv: str, field_csv: str, floor: float, home_tol: float) -> dict:
    columns, home_x, home_labels = read(home_csv, "Training data", True)
    field_columns, x, labels = read(field_csv, "Field data", False)
    if set(columns) != set(field_columns):
        odd = sorted(set(columns) ^ set(field_columns))
        raise TableError(f"The two tables need the same columns. Only in one of them: {', '.join(odd[:5])}.")
    x = x[:, [field_columns.index(c) for c in columns]]
    counts = Counter(home_labels)
    if len(home_labels) < MIN_HOME:
        raise TableError(f"Training data: at least {MIN_HOME} rows are needed. This has {len(home_labels)}.")
    if not 2 <= len(counts) <= MAX_CLASSES or min(counts.values()) < 5:
        raise TableError(f"Training data: between 2 and {MAX_CLASSES} labels, each on at least 5 rows.")
    if len(x) < 20:
        raise TableError("Field data: at least 20 rows are needed.")
    names = sorted(set(home_labels) | {v for v in labels if v})
    if len(names) > 2 * MAX_CLASSES:
        raise TableError(f"Field data: at most {2 * MAX_CLASSES} different labels in both tables together.")

    number = {name: i for i, name in enumerate(names)}
    home_y = np.array([number[v] for v in home_labels])
    held = _held_out(home_y)
    base = Base(home_x[~held], home_y[~held], home_x[held], home_y[held], names, lambda v: v, column_level)

    truth = np.array([number.get(v, -1) for v in labels])
    known = np.random.default_rng(11).permutation(np.flatnonzero(truth >= 0))
    teach, proof = np.sort(known[: len(known) // 4]), np.sort(known[len(known) // 4:])
    judged = [rules.judge(attempt(base, r, x, truth, proof, teach)[0], floor, home_tol, ALPHA) for r in rules.REPAIRS]
    home_right = float((base.answers(base.held_x) == base.held_y).mean())
    confidence = float(base.probabilities(x).max(1).mean())
    index = {c: rules.psi(base.x[:, i], x[:, i]) for i, c in enumerate(columns)}
    loud = sorted(index, key=index.get, reverse=True)[:5]
    new = sorted({v for v in labels if v} - set(home_labels))
    return {"rows": {"home": len(home_x), "field": len(x), "labelled": len(known)},
            "labels": {"proof": len(proof), "teach": len(teach)}, "home_right": home_right, "confidence": confidence,
            "drift": [{"column": c, "index": round(index[c], 2), "alarm": alarm(index[c])} for c in loud],
            "new_labels": new, "repairs": [as_dict(j) for j in judged],
            "decision": vars(_decide(judged, floor, home_tol, len(proof)))}


def _held_out(y: np.ndarray) -> np.ndarray:
    """A random three tenths of every class."""
    rng = np.random.default_rng(7)
    held = np.zeros(len(y), bool)
    for c in np.unique(y):
        where = rng.permutation(np.flatnonzero(y == c))
        held[where[: max(1, round(0.3 * len(where)))]] = True
    return held


def _decide(judged: list[rules.Judged], floor: float, home_tol: float, proof: int) -> rules.Decision:
    """The sample feeds have a plan of four rounds. Here the reader may bring up to four times today's labels."""
    d = rules.decide(judged, floor, ALPHA, 1, 4, max(proof, 30), home_tol)
    if d.action != "label":
        return d
    need = [rules.labels_needed(j.score.right / j.score.n, floor, ALPHA, 2000)
            for j in judged if j.status == "unproven" and j.score.n and j.score.home_loss <= home_tol + 1e-9]
    need = [n for n in need if n]
    more = f" About {math.ceil(min(need) * 4 / 3)} labelled field rows in all would settle it at today's rate." \
        if need else ""
    return rules.Decision("label", None, "Label more field rows", d.why + more)


def sample() -> dict:
    """Pump readings. In the field one sensor reports in another unit, and most rows have no label."""
    rng = np.random.default_rng(3)
    names = ["normal", "worn bearing", "cavitation"]
    middle = np.array([[62.0, 2.1, 5.2], [78.0, 4.4, 5.0], [65.0, 3.4, 3.1]])

    def rows(n):
        y = rng.choice(3, n, p=[0.5, 0.25, 0.25])
        return middle[y] + rng.normal(0, [4.0, 0.5, 0.45], (n, 3)), y

    def text(x, y, keep):
        lines = ["temperature,vibration,pressure,label"]
        lines += [f"{a:.1f},{b:.2f},{c:.2f},{names[k] if i < keep else ''}"
                  for i, ((a, b, c), k) in enumerate(zip(x, y, strict=True))]
        return "\n".join(lines)

    home_x, home_y = rows(400)
    x, y = rows(300)
    x[:, 0] = x[:, 0] * 1.8 + 32
    return {"home_csv": text(home_x, home_y, 400), "field_csv": text(x, y, 120)}

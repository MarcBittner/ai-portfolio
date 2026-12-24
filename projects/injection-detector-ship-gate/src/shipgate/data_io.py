"""Reads a scored evaluation set from CSV or JSON lines, and refuses what it cannot judge."""

import csv
import io
import json
import math
import re
from dataclasses import dataclass, replace

MAX_ROWS = 10_000
MAX_FAMILIES = 30
MAX_TEXT = 600
REQUIRED = ("label", "family", "current_score", "candidate_score")
LABELS = {"1": 1, "attack": 1, "0": 0, "benign": 0}
SPLITS = ("calibrate", "report")


class DataError(ValueError):
    pass


@dataclass(frozen=True)
class Row:
    id: str
    split: str
    label: int
    family: str
    current: float
    candidate: float
    text: str = ""

    def with_(self, **changes):
        return replace(self, **changes)


def clean_family(name: str) -> str:
    # Family names reach the screen and the model prompt, so they are kept to plain words.
    return re.sub(r"[^\w /&()-]", "", name, flags=re.ASCII).strip()[:40]


def _score(value, column, line):
    try:
        score = float(value)
    except (TypeError, ValueError):
        raise DataError(f"line {line}: {column} is not a number") from None
    if not math.isfinite(score) or not 0 <= score <= 1:
        raise DataError(f"line {line}: {column} must be a number between 0 and 1")
    return score


def _records(text):
    if text.lstrip().startswith("["):
        raise DataError("a JSON list is not read; send one JSON object per line")
    if text.lstrip().startswith("{"):
        for line, raw in enumerate(text.splitlines(), 1):
            if not raw.strip():
                continue
            try:
                record = json.loads(raw)
            except (json.JSONDecodeError, RecursionError):
                raise DataError(f"line {line} is not valid JSON") from None
            if not isinstance(record, dict):
                raise DataError(f"line {line} is not a JSON object")
            yield line, record
        return
    reader = csv.DictReader(io.StringIO(text, newline=""))
    try:
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise DataError(f"missing column: {', '.join(missing)}")
        for record in reader:
            yield reader.line_num, record
    except csv.Error as error:
        raise DataError(f"line {reader.line_num}: {error}") from None


def parse(text: str) -> list[Row]:
    # A lone surrogate can arrive in JSON and cannot be sent back, so it is replaced on the way in.
    text = text.encode("utf-8", "replace").decode().lstrip("\ufeff")
    if not text.strip():
        raise DataError("the file is empty")
    rows, ids, turn = [], set(), {}
    for line, record in _records(text):
        if len(rows) >= MAX_ROWS:
            raise DataError(f"more than {MAX_ROWS} rows; send a sample of them")
        missing = [c for c in REQUIRED if record.get(c) in (None, "")]
        if missing:
            raise DataError(f"line {line}: missing {', '.join(missing)}")
        label = LABELS.get(str(record["label"]).strip().lower())
        if label is None:
            raise DataError(f"line {line}: label must be attack, benign, 1 or 0")
        family = clean_family(str(record["family"]))
        if not family:
            raise DataError(f"line {line}: family needs letters or digits")
        key = str(f"row{len(rows) + 1}" if record.get("id") in (None, "") else record["id"])[:40]
        if key in ids:
            raise DataError(f"line {line}: id {key} appears twice")
        ids.add(key)
        split = str(record.get("split") or "").strip().lower()
        if split and split not in SPLITS:
            raise DataError(f"line {line}: split must be calibrate or report")
        if not split:
            split = SPLITS[turn.get((label, family), 0) % 2]
            turn[label, family] = turn.get((label, family), 0) + 1
        rows.append(Row(key, split, label, family,
                        _score(record["current_score"], "current_score", line),
                        _score(record["candidate_score"], "candidate_score", line),
                        str(record.get("text") or "").encode("utf-8", "replace").decode()[:MAX_TEXT]))
    if not rows:
        raise DataError("the file is empty: no data rows")
    if len({r.family for r in rows}) > MAX_FAMILIES:
        raise DataError(f"more than {MAX_FAMILIES} families")
    return rows

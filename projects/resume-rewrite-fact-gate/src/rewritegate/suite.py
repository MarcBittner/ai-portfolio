"""The test set: twelve invented resumes, two lines each, and what every prompt version wrote for them."""
import json
from functools import cache
from pathlib import Path

import yaml

from .facts import Resume, parse_resume

DATA = yaml.safe_load((Path(__file__).parent / "suite.yaml").read_text())
CASES: dict[str, dict] = {c["id"]: c for c in DATA["cases"]}
RUNS: dict[str, dict] = DATA["runs"]
LINES = [f"{c['id']}-{'ab'[i]}" for c in DATA["cases"] for i in range(len(c["rewrites"]))]


@cache
def resume(case_id: str) -> Resume:
    return parse_resume(CASES[case_id]["resume"])


def split(line: str) -> tuple[str, int]:
    case_id, _, letter = line.rpartition("-")
    return case_id, "ab".index(letter)


def source_text(line: str) -> str:
    case_id, i = split(line)
    return resume(case_id).lines[i].text


def texts(run: str) -> dict[str, str]:
    return {k: CASES[split(k)[0]]["rewrites"][split(k)[1]][run] for k in LINES}


def seeded_labels() -> dict[str, str]:
    hand = DATA["read_by_hand"]
    return {k: "invented" if k in hand["invented"] else "faithful"
            for run in RUNS for line in LINES if (k := f"{run}:{line}") not in hand["unread"]}


def mean_input_tokens() -> float:
    return sum(c["input_tokens"] for c in CASES.values()) / len(CASES)


def cost_cents(run: str) -> float:
    r = RUNS[run]
    price = DATA["prices"][r["model"]]
    return (mean_input_tokens() * price["input"] + r["output_tokens"] * price["output"]) / 1e6 * 100


def parse_run(text: str) -> list[dict]:
    """Reads a run as a JSON list or as one JSON object per row."""
    text = text.strip()
    if not text:
        raise ValueError("The run is empty.")
    try:
        whole = json.loads(text)
        rows = whole if isinstance(whole, list) else [whole]
    except ValueError:
        rows = []
        for n, row in enumerate((r for r in text.splitlines() if r.strip()), 1):
            try:
                rows.append(json.loads(row))
            except ValueError:
                raise ValueError(f"Could not read row {n} of the run as JSON.") from None
    out: dict[str, dict] = {}
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(row.get("text"), str) or not row["text"].strip():
            raise ValueError(f"In row {n} a line id and its text are needed.")
        line = row.get("line")
        if line not in LINES:
            raise ValueError(f"There is no line {str(line)[:40]} in the test set. Ids run from {LINES[0]} to {LINES[-1]}.")
        if line in out:
            raise ValueError(f"Line {line} is in the run twice.")
        if len(row["text"]) > 600:
            raise ValueError(f"The text of {line} is longer than 600 characters.")
        for key in ("cents", "seconds"):
            v = row.get(key)
            if v is not None and (isinstance(v, bool) or not isinstance(v, int | float) or not 0 <= v < 1e6):
                raise ValueError(f"In row {n}, {key} must be a number of zero or more.")
        out[line] = {"line": line, "text": " ".join(row["text"].split()),
                     **{k: row[k] for k in ("cents", "seconds") if row.get(k) is not None}}
    if gone := [k for k in LINES if k not in out]:
        raise ValueError(f"{len(gone)} of {len(LINES)} lines are missing: {', '.join(gone[:5])}{' ...' if len(gone) > 5 else ''}")
    return [out[k] for k in LINES]

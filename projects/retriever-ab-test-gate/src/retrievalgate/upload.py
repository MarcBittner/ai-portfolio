"""Reads a visitor's own log: one line per save, comma separated, with a header."""
import csv
import io
import math

import numpy as np

from . import feed

COLUMNS = ("person", "p_shown", "found_now", "found_new", "slot_now", "slot_new")
MOST_ROWS = 50_000


class BadLog(ValueError):
    pass


def parse(text: str) -> dict:
    lines = csv.reader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
    try:
        head = [h.strip().lower() for h in next(lines, [])]
        missing = [c for c in COLUMNS if c not in head]
        if missing:
            raise BadLog(f"The first line must name the columns. Missing: {', '.join(missing)}.")
        at = {c: head.index(c) for c in (*COLUMNS, "slice") if c in head}
        people, out = {}, {c: [] for c in (*COLUMNS, "slice")}
        for row in lines:
            if not any(cell.strip() for cell in row):
                continue
            n = lines.line_num
            if len(row) != len(head):
                raise BadLog(f"Line {n} has {len(row)} values, the first line has {len(head)}.")
            if len(out["person"]) == MOST_ROWS:
                raise BadLog(f"The log is longer than {MOST_ROWS:,} saves. Take a sample of people, not of rows.")
            cell = {c: row[i].strip() for c, i in at.items()}
            if not cell["person"]:
                raise BadLog(f"Line {n}: person is empty.")
            try:
                chance = float(cell["p_shown"])
            except ValueError:
                chance = math.nan
            if not 1e-9 <= chance <= 1:
                raise BadLog(f"Line {n}: p_shown must be above 0 and at most 1. "
                             "A post that could not be shown cannot be in the log.")
            for c in COLUMNS[2:]:
                if cell[c] not in ("0", "1"):
                    raise BadLog(f"Line {n}: {c} must be 0 or 1.")
            for side in ("now", "new"):
                if cell[f"slot_{side}"] == "1" and cell[f"found_{side}"] == "0":
                    raise BadLog(f"Line {n}: slot_{side} is 1 but found_{side} is 0. "
                                 "A post gets a slot only when it was found.")
            out["person"].append(people.setdefault(cell["person"], len(people)))
            out["p_shown"].append(chance)
            for c in COLUMNS[2:]:
                out[c].append(cell[c] == "1")
            out["slice"].append((cell.get("slice") or "all")[:60])
    except csv.Error as e:
        raise BadLog(f"Line {lines.line_num} is not valid CSV. Check its quotes and commas.") from e
    if len(people) < 2:
        raise BadLog("The log needs saves from at least 2 people.")
    if not any(out["slot_now"]):
        raise BadLog("No save has slot_now = 1, so there is nothing to compare the new run with.")
    return {"person": np.array(out["person"]), "p_shown": np.array(out["p_shown"]), "slice": np.array(out["slice"]),
            **{c: np.array(out[c], bool) for c in COLUMNS[2:]}}


def example(run: str, beside: bool, depth: int, days: int, people: int | None = None) -> str:
    m = feed.B["log_day"] < days
    if people:
        m = m & (feed.B["log_person"] < people)
    now, new = feed.flags("production", False, depth), feed.flags(run, beside, depth)
    fresh = feed.B["fresh"][feed.B["log_post"]]
    lines = [",".join((*COLUMNS, "slice"))]
    for p, c, fn, fw, sn, sw, f in zip(feed.B["log_person"][m], feed.B["log_chance"][m], now[0][m], new[0][m],
                                       now[1][m], new[1][m], fresh[m]):
        lines.append(f"p{p},{c:.6g},{fn:d},{fw:d},{sn:d},{sw:d},{'fresh posts' if f else 'older posts'}")
    return "\n".join(lines) + "\n"

"""The same gate for results from a real runner, as CSV."""

import csv
import io
import json
import math

from .rules import judge, next_round

MAX_ROWS, MAX_PAIRS = 20_000, 200
NEEDED = ("pair", "seed", "old", "new")
COLUMNS = "pair,seed,old,new and, if you have them, range_used and broken_again"


class BadResults(ValueError):
    pass


def _number(text, line, column):
    try:
        value = float(text)
    except ValueError:
        raise BadResults(f"Line {line}: {column} is {text[:30]!r}, which is not a number.") from None
    if math.isinf(value):
        raise BadResults(f"Line {line}: {column} is infinite.")
    return None if math.isnan(value) else value


def parse(text):
    """{pair: {seed: (old, new, broken_again, range_used)}}. An empty score is a broken picture."""
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff").strip()))
    try:
        rows = list(reader)
    except csv.Error as err:
        raise BadResults(f"This is not a CSV file: {err}.") from None
    if not rows:
        raise BadResults(f"There is nothing to judge. The first line must name the columns: {COLUMNS}.")
    head = [h.strip().lower() for h in rows[0]]
    missing = [c for c in NEEDED if c not in head]
    if missing:
        raise BadResults(f"The first line has no column {', '.join(missing)}. It must name: {COLUMNS}.")
    if len(rows) > MAX_ROWS + 1:
        raise BadResults(f"More than {MAX_ROWS} lines.")
    pairs = {}
    for line, row in enumerate(rows[1:], 2):
        if not any(c.strip() for c in row):
            continue
        cells = dict(zip(head, (c.strip() for c in row), strict=False))
        if not cells.get("pair") or not cells.get("seed"):
            raise BadResults(f"Line {line}: the pair or the seed is empty.")
        seeds = pairs.setdefault(cells["pair"][:80], {})
        if cells["seed"] in seeds:
            raise BadResults(f"Line {line}: seed {cells['seed'][:30]} is there twice for {cells['pair'][:80]}.")
        old, new = (_number(cells[c], line, c) if cells.get(c) else None for c in ("old", "new"))
        again = cells.get("broken_again", "").lower() not in ("no", "false", "0")
        used = _number(cells["range_used"], line, "range_used") if cells.get("range_used") else 0.0
        seeds[cells["seed"]] = (old, new, again, used or 0.0)
    if not pairs:
        raise BadResults("There are column names but no results below them.")
    scores = [q for seeds in pairs.values() for s in seeds.values() for q in s[:2] if q is not None]
    if any(scores) and all(0 <= q <= 1 for q in scores):
        raise BadResults("These scores run from 0 to 1. The gate needs 0 to 100: multiply old and new by 100.")
    if len(pairs) > MAX_PAIRS:
        raise BadResults(f"More than {MAX_PAIRS} pairs.")
    return pairs


def judge_all(pairs, allowed_loss):
    out = {}
    for pair, seeds in pairs.items():
        old, new, again, used = zip(*seeds.values(), strict=True)
        out[pair] = judge(old, new, allowed_loss, len(pairs), again, max(used))
    return out


def next_matrix(verdicts, pairs=None):
    """The strategy.matrix of the next CI round: only the pairs that still need seeds.

    pairs: the parsed file, so that the new seeds start after the last one in it.
    """
    include = []
    for pair, v in verdicts.items():
        following = next_round(v.n)
        if v.state == "more" and following:
            ran = [int(s) for s in pairs[pair] if s.isdecimal()] if pairs else []
            include.append({"pair": pair, "first_seed": max([v.n, *(s + 1 for s in ran)]), "seeds": following - v.n})
    return json.dumps({"include": include})


def explain(v, allowed_loss, rerun=True):
    """rerun: whether we know that a broken picture was made a second time."""
    if v.reason == "broken":
        return f"{v.broken} of {v.n} pictures broke" + (", and broke again on a second run" if rerun else "")
    if v.reason == "range":
        # Rounded down: 99.97% must not read as 100%, which would be a break.
        used = int(v.range_used * 1000) / 10
        return f"pictures are whole but use {used:g}% of the number range"
    if v.loss is None:
        return "too few whole pictures to compare"
    if v.state == "block":
        return f"loses at least {v.low:.1f} points, {allowed_loss:g} allowed"
    if v.state == "pass":
        return f"loses at most {max(v.high, 0):.1f} points, {allowed_loss:g} allowed"
    if v.reason == "limit":
        return f"still unclear after {v.n} seeds: between {v.low:.1f} and {v.high:.1f} points"
    return f"unclear: between {v.low:.1f} and {v.high:.1f} points"

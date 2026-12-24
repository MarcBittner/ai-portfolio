"""The part of the Datadog metric monitor query language this tool can replay, and nothing else.

    avg(last_5m):sum:errors{service:api} by {site}.as_count() / sum:hits{service:api} by {site}.as_count() * 100 > 5

What is not understood raises QueryError. A monitor that cannot be replayed must never look like one that stayed quiet.
"""
import math
import re
from dataclasses import dataclass

import numpy as np

from .data import Dataset

MAX_WINDOW = 1440
MAX_LENGTH = 1000
MAX_GROUPS = 60
UNIT = {"m": 1, "h": 60, "d": 1440}


class QueryError(ValueError):
    pass


@dataclass(frozen=True)
class Term:
    space: str
    metric: str
    scope: tuple
    by: tuple
    modifier: str
    zero: bool = False


@dataclass(frozen=True)
class Query:
    agg: str
    window: int
    expr: tuple  # ("term", Term) | ("num", float) | (op, left, right)
    op: str
    threshold: float

    @property
    def terms(self) -> list[Term]:
        def walk(e):
            if e[0] == "term":
                return [e[1]]
            return [] if e[0] == "num" else walk(e[1]) + walk(e[2])
        return walk(self.expr)

    @property
    def by(self) -> tuple:
        return max((t.by for t in self.terms), key=len)


HEAD = re.compile(r"\s*(avg|sum|min|max)\(\s*last_(\d+)([mhd])\s*\)\s*:")
TERM = re.compile(r"(avg|sum|min|max):([A-Za-z][\w./]*)\{([^{}]*)\}(?:\s*by\s*\{([^{}]*)\})?((?:\.\w+\(\))*)")
NUMBER = re.compile(r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
TAIL = re.compile(r"(>=|<=|>|<)\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*$")
FILTER = re.compile(r"!?[\w./-]+:[\w./@*-]+$")


def parse(text: str) -> Query:
    text = " ".join(text.split())
    if not text:
        raise QueryError("the query is empty")
    if len(text) > MAX_LENGTH:
        raise QueryError(f"the query is too long (limit {MAX_LENGTH} characters)")
    if text.count("(") > 40:
        raise QueryError("the query is too long: more than 40 brackets")
    head = HEAD.match(text)
    if not head:
        start = re.match(r"\s*(\w+)\(", text)
        if start and start[1] not in ("avg", "sum", "min", "max"):
            raise QueryError(f"{start[1]}() is not supported here, only avg, sum, min and max over a window")
        raise QueryError("the query must start with a window such as avg(last_5m):")
    window = int(head[2]) * UNIT[head[3]]
    if not 1 <= window <= MAX_WINDOW:
        raise QueryError("the window must be between 1 minute and 1 day")
    body = text[head.end():]
    tail = TAIL.search(body)
    if not tail:
        raise QueryError("the query must end with a comparison such as > 5")
    body = body[:tail.start()].strip()
    if re.search(r"[<>=]", re.sub(r"\{[^{}]*\}", "", body)):
        raise QueryError("only one threshold is allowed")
    expr, pos = _sum(body, 0)
    if _skip(body, pos) != len(body):
        raise QueryError(f"cannot read '{body[pos:pos + 40].strip()}'")
    q = Query(head[1], window, expr, tail[1], float(tail[2]))
    if not math.isfinite(q.threshold):
        raise QueryError("the threshold is too large")
    if not q.terms:
        raise QueryError("the query names no metric")
    groupings = {t.by for t in q.terms if t.by}
    if len(groupings) > 1:
        raise QueryError("all parts of the query must be grouped by the same tags")
    return q


def _skip(s, i):
    while i < len(s) and s[i] == " ":
        i += 1
    return i


def _sum(s, i):
    left, i = _product(s, i)
    while (j := _skip(s, i)) < len(s) and s[j] in "+-":
        right, i = _product(s, j + 1)
        left = (s[j], left, right)
    return left, i


def _product(s, i):
    left, i = _atom(s, i)
    while (j := _skip(s, i)) < len(s) and s[j] in "*/":
        right, i = _atom(s, j + 1)
        left = (s[j], left, right)
    return left, i


def _atom(s, i):
    i = _skip(s, i)
    if s.startswith("(", i):
        inner, j = _sum(s, i + 1)
        j = _skip(s, j)
        if not s.startswith(")", j):
            raise QueryError("a bracket is not closed")
        return inner, j + 1
    if s.startswith("default_zero(", i):
        inner, j = _atom(s, i + len("default_zero("))
        j = _skip(s, j)
        if inner[0] != "term" or not s.startswith(")", j):
            raise QueryError("default_zero() is supported around one metric only")
        t = inner[1]
        return ("term", Term(t.space, t.metric, t.scope, t.by, t.modifier, True)), j + 1
    if m := TERM.match(s, i):
        return ("term", _term(m)), m.end()
    if m := NUMBER.match(s, i):
        return ("num", float(m[0])), m.end()
    if m := re.compile(r"(\w+)\(").match(s, i):
        raise QueryError(f"the function {m[1]}() is not supported here")
    raise QueryError(f"cannot read '{s[i:i + 40]}'. A metric is written avg:name{{scope}}")


def _term(m) -> Term:
    scope = tuple(p.strip() for p in m[3].split(",") if p.strip())
    for p in scope:
        if p != "*" and not FILTER.match(p):
            raise QueryError(f"cannot read the scope '{p}'. Use tag:value parts with commas between them")
    by = tuple(p.strip() for p in (m[4] or "").split(",") if p.strip())
    for k in by:
        if not re.fullmatch(r"[\w./-]+", k):
            raise QueryError(f"cannot group by '{k}'")
    modifier = m[5].strip(".")
    if modifier not in ("", "as_count()", "as_rate()"):
        raise QueryError(f".{modifier} is not supported here")
    return Term(m[1], m[2], scope, by, modifier[:-2])


def matches(tags: dict, scope: tuple) -> bool:
    for part in scope:
        if part == "*":
            continue
        negate = part.startswith("!")
        key, value = part.lstrip("!").split(":", 1)
        have = tags.get(key)
        hit = have is not None and re.fullmatch(re.escape(value).replace(r"\*", ".*"), have) is not None
        if hit == negate:
            return False
    return True


def _groups(term: Term, data: Dataset) -> dict:
    """One line per group: the series of a group are joined minute by minute."""
    if not any(s.metric == term.metric for s in data.series):
        raise QueryError(f"no data for the metric {term.metric}")
    groups = {}
    for s in data.series:
        if s.metric == term.metric and matches(s.tags, term.scope) and all(k in s.tags for k in term.by):
            groups.setdefault(tuple(s.tags[k] for k in term.by), []).append(s.values)
    if not groups:
        raise QueryError(f"no series of {term.metric} matches the scope and grouping")
    if len(groups) > MAX_GROUPS:
        raise QueryError(f"more than {MAX_GROUPS} groups")
    out = {}
    for key, rows in groups.items():
        line = rows[0].astype(float) if len(rows) == 1 else _join(term.space, rows)
        if term.modifier == "as_rate":
            line = line / 60
        out[key] = np.nan_to_num(line, nan=0.0) if term.zero else line
    return out


def _join(how, rows):
    stack = np.stack(rows).astype(float)
    missing = np.isnan(stack)
    n = (~missing).sum(axis=0)
    if how in ("sum", "avg"):
        total = np.where(missing, 0, stack).sum(axis=0)
        out = total / np.maximum(n, 1) if how == "avg" else total
    elif how == "max":
        out = np.where(missing, -np.inf, stack).max(axis=0)
    else:
        out = np.where(missing, np.inf, stack).min(axis=0)
    return np.where(n == 0, np.nan, out)


def roll(a: np.ndarray, window: int, how: str, full: bool) -> np.ndarray:
    """Value of the window that ends with each minute, that minute included."""
    missing = np.isnan(a)
    seen = np.cumsum(~missing)
    seen[window:] = seen[window:] - seen[:-window].copy()
    if how in ("sum", "avg"):
        total = np.cumsum(np.where(missing, 0, a))
        total[window:] = total[window:] - total[:-window].copy()
        out = total / np.maximum(seen, 1) if how == "avg" else total
        out = np.round(out, 9)  # running sums leave dust that would cross a threshold of 0
    else:
        pick, worst = (np.maximum, -np.inf) if how == "max" else (np.minimum, np.inf)
        out, span = np.where(missing, worst, a), 1
        while span < window:
            step = min(span, window - span)
            out[step:] = pick(out[step:], out[:-step].copy())
            span += step
    return np.where(seen < (window if full else 1), np.nan, out)


def _apply(expr, lines, key):
    if expr[0] == "num":
        return expr[1]
    if expr[0] == "term":
        groups = lines[expr[1]]
        return groups[key if expr[1].by else ()]
    a, b = _apply(expr[1], lines, key), _apply(expr[2], lines, key)
    if expr[0] == "/":
        b = np.where(np.asarray(b) == 0, np.nan, b)
        return a / b
    return a * b if expr[0] == "*" else a + b if expr[0] == "+" else a - b


def _keys(q: Query, lines: dict) -> list:
    sets = [set(lines[t]) for t in q.terms if t.by]
    return sorted(set.intersection(*sets)) if sets else [()]


def evaluate(q: Query, data: Dataset, full_window: bool = True) -> dict:
    """The value the monitor compares, for every group and every minute. NaN where it had nothing to compare."""
    with np.errstate(over="ignore", invalid="ignore"):
        out = _evaluate(q, data, full_window)
    if any(np.isinf(v).any() for v in out.values()):
        raise QueryError("the query gives numbers that are too large")
    return out


def _evaluate(q: Query, data: Dataset, full_window: bool) -> dict:
    lines = {t: _groups(t, data) for t in set(q.terms)}
    # With sum() and .as_count() the counts of the window are added up first and divided afterwards.
    if q.agg == "sum" and all(t.modifier == "as_count" for t in q.terms):
        rolled = {t: {k: roll(v, q.window, "sum", full_window) for k, v in g.items()} for t, g in lines.items()}
        return {k: np.asarray(_apply(q.expr, rolled, k), dtype=float) for k in _keys(q, lines)}
    return {k: roll(np.asarray(_apply(q.expr, lines, k), dtype=float), q.window, q.agg, full_window)
            for k in _keys(q, lines)}


def gaps(q: Query, data: Dataset) -> dict:
    """The same groups before the window: used to see when a group stopped sending."""
    lines = {t: _groups(t, data) for t in set(q.terms)}
    # A ratio without traffic is still reporting, so only the inputs decide what is missing.
    return {k: np.logical_or.reduce([np.isnan(lines[t][k if t.by else ()]) for t in q.terms])
            for k in _keys(q, lines)}


def violates(values: np.ndarray, op: str, limit: float) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return {">": values > limit, ">=": values >= limit, "<": values < limit, "<=": values <= limit}[op]

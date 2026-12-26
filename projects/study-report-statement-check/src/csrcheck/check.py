"""Compares each claim with the source tables. What it cannot tie to one cell goes to a person; it is never passed."""

import re
from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal

from .read import Mention, Number, arms_in, mentions, nearest, numbers, plain, sentences
from .tables import STATS, Cell, Tables

COMPARED = {"diff", "ci_low", "ci_high", "p"}
JUDGEMENT = re.compile(
    r"\b(?:safe and (?:well[- ])?tolerated|well[- ]tolerated|(?:favou?rable|acceptable|good) safety profile|clinically (?:meaningful|relevant)"
    r"|proves?|proven|proved|superior(?:ity)?|excellent|promising|remarkabl[ey]|impressive|effective)\b", re.IGNORECASE)
SIGNIFICANT = re.compile(r"\b(?:statistically )?(?:non-?)?significan(?:t|tly|ce)\b", re.IGNORECASE)
NEGATED = re.compile(r"\b(?:not|no|neither|nor|without|failed|miss(?:ed|es)?)\b", re.IGNORECASE)
MORE = re.compile(r"\b(?:higher|greater|larger|more)\b", re.IGNORECASE)
LESS = re.compile(r"\b(?:lower|fewer|smaller|less)\b", re.IGNORECASE)
FALL = re.compile(r"\b(?:reduc\w+|decreas\w+|declin\w+|fell|drop\w*|lower\w*)\b", re.IGNORECASE)
WORDS_ONLY = re.compile(
    r"\b(?:related to|caused by|because of the (?:study )?drug|mild|moderate|severe|resolved|transient|most patients|majority"
    r"|doubled|tripled|halved|twice|dose[- ]dependent\w*|trend\w*|similar|comparable)\b", re.IGNORECASE)
SPLIT = re.compile(r";|,?\s+(?:but|while|whereas|although|however)\b", re.IGNORECASE)


@dataclass
class Finding:
    level: str  # ok, wrong, unclear
    kind: str
    text: str
    said: str = ""
    start: int = -1
    end: int = -1
    cell: str = ""


def fits(n: Number, cell: Cell) -> bool:
    """A number agrees when it is the table's number, or that number rounded half up to the places written."""
    if cell.stat == "p":
        if n.below:
            return cell.value <= n.value if cell.below else cell.value < n.value
        return not cell.below and _round(cell.value, n.places) == n.value
    if n.below or n.places > max(0, -cell.value.as_tuple().exponent):
        return n.value == cell.value and not n.below
    return _round(cell.value, n.places) == n.value


def _round(x: Decimal, places: int) -> Decimal:
    return x.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def show(c: Cell) -> str:
    return c.shown + ("%" if c.stat == "pct" else "")


class Reader:
    """Reads a section in order, because 'the difference was' takes its subject from the sentence before."""

    def __init__(self, tables: Tables, alpha: float = 0.05):
        self.t = tables
        self.alpha = Decimal(str(alpha))
        self.last: str | None = None
        self.covered: set[str] = set()

    def sentence(self, raw: str) -> dict:
        s = plain(raw)
        low = s.lower()
        named = mentions(low, self.t.words)
        arms = arms_in(low, self.t)
        found = numbers(low, named + arms)
        out: list[Finding] = []
        if named:
            self.last = named[-1].name
        self._bind(low, found, named, arms)
        for n in found:
            out.append(self._number(low, n))
        out += self._context(low, found, named)
        out += self._significance(low, named, arms)
        out += self._direction(low, named, arms)
        out += [Finding("wrong", "judgement", f'"{m[0]}" is a judgement. A results section states what was measured.', m[0], m.start(), m.end())
                for m in JUDGEMENT.finditer(s)]
        out += [Finding("unclear", "words only", f'The tables cannot settle "{m[0]}". A person has to check it.', m[0], m.start(), m.end())
                for m in WORDS_ONLY.finditer(s)]
        level = "wrong" if any(f.level == "wrong" for f in out) else "unclear" if any(f.level == "unclear" for f in out) else "ok" if out else "none"
        if level == "none" and (named or arms):
            level = "unclear"
            out.append(Finding("unclear", "no claim", "It names a result or a group, but no number or comparison that can be checked."))
        return {"text": raw, "level": level, "findings": [asdict(f) for f in out],
                "measures": list(dict.fromkeys(m.name for m in named)) or ([self.last] if self.last and out else [])}

    def _bind(self, low: str, found: list[Number], named: list[Mention], arms: list[Mention]) -> None:
        first = found[0].start if found else 0
        lists = "respectively" in low
        # A p-value or a difference belongs to a dose; the control is only what it is measured against.
        main = [a for a in arms if not a.comparator and a.name != self.t.control]
        for n in found:
            m = nearest(low, n, first, named)
            n.measure = m.name if m else self.last
            if n.stat == "value":
                n.stat = self._plain(low, n)
            pool = main if n.stat in COMPARED else arms
            if lists:
                same = [x for x in found if x.stat == n.stat or (x.stat == "value" and n.stat in ("mean", "diff"))]
                if len(same) == len(pool):
                    n.arm = pool[same.index(n)].name
                else:
                    n.why_not = f'"respectively" joins {len(same)} numbers to {len(pool)} groups'
                continue
            a = nearest(low, n, first, pool)
            if a:
                n.arm = a.name
            elif n.stat in COMPARED and n.measure:
                only = {c.arm for c in self.t.of(n.measure, stat=n.stat)}
                n.arm = only.pop() if len(only) == 1 else None

    def _plain(self, low: str, n: Number) -> str:
        have = {c.stat for c in self.t.of(n.measure)} if n.measure else set()
        if "diff" in have and re.search(r"\bdifferen\w+\b", low[: n.start]):
            return "diff"
        if "mean" in have:
            return "mean"
        return "diff" if "diff" in have else "n" if n.places == 0 else "value"

    def _number(self, low: str, n: Number) -> Finding:
        def finding(level: str, kind: str, text: str, cell: Cell | None = None) -> Finding:
            return Finding(level, kind, text, n.text, n.start, n.end, cell.id if cell else "")

        if n.why_not:
            return finding("unclear", "group", f"{n.why_not}. Say which number belongs to which group.")
        if not n.measure:
            return finding("unclear", "result", "No result from the tables is named near this number.")
        if n.stat == "value" or not self.t.of(n.measure, stat=n.stat):
            return finding("wrong", "no source", f"No table gives a {STATS.get(n.stat, 'number like this')} for {n.measure}.")
        if not n.arm and n.stat == "n" and n.value == 0:
            cells = self.t.of(n.measure, stat="n")
            self.covered |= {c.id for c in cells}
            some = [c for c in cells if c.value != 0]
            if some:
                return finding("wrong", "value", f"Table {some[0].table} gives {some[0].shown} for {some[0].arm}.", some[0])
            return finding("ok", "match", f"Table {cells[0].table}: 0 in each group.", cells[0])
        if not n.arm:
            return finding("unclear", "group", f"The sentence does not say which group this {STATS[n.stat]} belongs to.")
        cells = self.t.of(n.measure, n.arm, n.stat)
        if not cells:
            return finding("wrong", "no source", f"No table gives a {STATS[n.stat]} of {n.measure} for {n.arm}.")
        visit = self._visit(low, cells)
        cell = visit or cells[0]
        if len(cells) > 1 and not visit:
            return finding("unclear", "visit", f"{n.measure} has {len(cells)} visits in the tables. Name the visit.")
        value = n
        if cell.stat in ("mean", "diff") and cell.value < 0 <= n.value and FALL.search(low[max(0, n.start - 60): n.start]):
            value = Number(**{**n.__dict__, "value": -n.value})  # 'a reduction of 0.92' is a change of -0.92
        self.covered.add(cell.id)
        if fits(value, cell):
            return finding("ok", "match", f"Table {cell.table}: {show(cell)} for {cell.arm}.", cell)
        others = [c for c in self.t.of(n.measure, stat=n.stat) if c.arm != n.arm and fits(value, c)]
        gives = f"Table {cell.table} gives {show(cell)} for {cell.arm}"
        if others:
            return finding("wrong", "other group", f"{n.text} is the {STATS[n.stat]} for {others[0].arm}. {gives}.", cell)
        return finding("wrong", "value", f"{gives}, not {n.text}.", cell)

    def _visit(self, low: str, cells: list[Cell]) -> Cell | None:
        return next((c for c in cells if c.visit and re.search(rf"\b{re.escape(c.visit.lower())}\b", low)), None)

    def _context(self, low: str, found: list[Number], named: list[Mention]) -> list[Finding]:
        """A right number under the wrong population or visit is still a wrong statement."""
        out = []
        measures = {n.measure for n in found if n.measure} or {m.name for m in named}
        cells = [c for m in measures for c in self.t.of(m)]
        if not cells:
            return out
        mine = {c.population for c in cells}
        for p in {c.population for c in self.t.cells} - mine:
            term = re.sub(r"\s+(?:set|population)$", "", p.lower())
            m = re.search(rf"\b{re.escape(term)}\b", low)
            if m:
                out.append(Finding("wrong", "population", f"{', '.join(sorted(measures))} is tabulated in the {', '.join(sorted(mine)).lower()}, not here.", m[0], *m.span()))
        visits = {c.visit.lower() for c in cells if c.visit}
        for m in re.finditer(r"\b(?:week|day|month|visit) \d+\b", low):
            if m[0] not in visits:
                has = f"The tables give {', '.join(sorted(measures))} at {', '.join(sorted(visits))}" if visits else f"The tables give no visit for {', '.join(sorted(measures))}"
                out.append(Finding("wrong", "visit", f"{has}, not at {m[0]}.", m[0], *m.span()))
        return out

    def _clauses(self, low: str):
        start = 0
        for m in [*SPLIT.finditer(low), None]:
            end = m.start() if m else len(low)
            yield start, end
            start = m.end() if m else end

    def _significance(self, low: str, named: list[Mention], arms: list[Mention]) -> list[Finding]:
        out: list[Finding] = []
        carried: list[str] = []
        for start, end in self._clauses(low):
            part = low[start:end]
            here = [a.name for a in arms if start <= a.start < end and not a.comparator and a.name != self.t.control]
            if re.search(r"\b(?:both|each|all|either|neither) (?:study drug |active |treatment )?(?:doses?|groups?|arms?)\b", part):
                here = [a for a in self.t.arms if a != self.t.control]
            carried = here or carried
            m = SIGNIFICANT.search(part)
            if not m:
                continue
            where = (m[0], start + m.start(), start + m.end())
            near = [x.name for x in named if x.start < end]
            measure = near[-1] if near else self.last
            if not measure or not self.t.of(measure, stat="p"):
                out.append(Finding("wrong", "no source", f"No table gives a p-value for {measure or 'this'}, so nothing here can be called significant.", *where))
                continue
            if not carried:
                out.append(Finding("unclear", "group", "It does not say which group the significance is about.", *where))
                continue
            no = bool(NEGATED.search(part)) or m[0].startswith("non")
            for arm in dict.fromkeys(carried):
                cell = self.t.one(measure, arm, "p")
                if not cell:
                    out.append(Finding("wrong", "no source", f"No table gives a p-value for {measure} with {arm}.", *where))
                    continue
                self.covered.add(cell.id)
                yes = cell.value < self.alpha or (cell.below and cell.value <= self.alpha)
                p = f"p {'<' if cell.below else '='} {cell.shown.lstrip('<')}"
                if yes == (not no):
                    out.append(Finding("ok", "match", f"Table {cell.table}: {p} for {arm}, {'below' if yes else 'not below'} {self.alpha}.", *where, cell.id))
                else:
                    out.append(Finding("wrong", "significance", f"Table {cell.table} gives {p} for {arm}, which is {'' if yes else 'not '}below {self.alpha}.", *where, cell.id))
        return out

    def _direction(self, low: str, named: list[Mention], arms: list[Mention]) -> list[Finding]:
        out: list[Finding] = []
        for start, end in self._clauses(low):
            part = low[start:end]
            here = [a for a in arms if start <= a.start < end]
            base = [a for a in here if a.comparator]
            mine = [a for a in here if not a.comparator]
            up, down = MORE.search(part), LESS.search(part)
            near = [x.name for x in named if x.start < end]
            measure = near[-1] if near else self.last
            if not base or not (up or down) or not measure:
                continue
            word = up or down
            where = (word[0], start + word.start(), start + word.end())
            if up and down or not mine:
                out.append(Finding("unclear", "direction", "It compares groups in a way that this check cannot follow.", *where))
                continue
            stat = next((s for s in ("pct", "mean", "n") if self.t.one(measure, base[0].name, s)), None)
            for a in mine:
                x, y = (self.t.one(measure, g, stat) if stat else None for g in (a.name, base[0].name))
                if not x or not y:
                    out.append(Finding("wrong", "no source", f"No table gives {measure} for both groups.", *where))
                    continue
                higher = bool(up)
                if stat == "mean" and re.search(r"\b(?:reduction|decrease|decline|drop|fall)\b", part):
                    higher = not higher  # a greater reduction is a lower change
                true = x.value > y.value if higher else x.value < y.value
                if NEGATED.search(part):
                    true = not true
                text = f"Table {x.table}: {show(x)} for {a.name}, {show(y)} for {base[0].name}."
                out.append(Finding("ok" if true else "wrong", "match" if true else "direction", text, *where, x.id))
        return out


def check(tables: Tables, text: str, alpha: float = 0.05) -> dict:
    reader = Reader(tables, alpha)
    rows = [reader.sentence(s) for s in sentences(text)]
    left: dict[tuple[str, str], dict] = {}
    for c in tables.cells:
        if c.must and c.id not in reader.covered:
            # A percent stands in for its count, and the other way round.
            twin = {"n": "pct", "pct": "n"}.get(c.stat)
            if twin and any(o.id in reader.covered for o in tables.of(c.measure, c.arm, twin) if o.visit == c.visit):
                continue
            row = left.setdefault((c.measure, c.arm), {"measure": c.measure, "arm": c.arm, "cells": [], "text": ""})
            row["cells"].append(c.id)
            row["text"] += f"{', ' if row['text'] else ''}{STATS[c.stat]} {show(c).replace('-', '−')}"
    count = {k: sum(r["level"] == k for r in rows) for k in ("ok", "wrong", "unclear", "none")}
    return {"sentences": rows, "left_out": list(left.values()), "count": count, "ready": bool(rows) and not (count["wrong"] or count["unclear"] or left)}

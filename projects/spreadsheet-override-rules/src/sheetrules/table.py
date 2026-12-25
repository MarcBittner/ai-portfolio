"""The working sheet as a table: which columns are formulas, which cells were typed over, and the sheet run as an app."""
from collections import Counter
from dataclasses import dataclass
from threading import Lock

from .formula import Formula, Unsupported, number, refs, relative

OFF = 0.005  # a typed number counts as following a rule when it is within half a percent of it
OPS = {"is": "is", "from": "is at least", "below": "is below"}


@dataclass(frozen=True)
class Rule:
    target: str  # header of the formula column it changes
    when: tuple  # ((header, op, value), ...)
    effect: str  # "set", "times" or "plus"
    value: object

    def as_dict(self):
        return {"target": self.target, "when": [list(w) for w in self.when], "effect": self.effect, "value": self.value}


def same(a, b):
    """Two values a reader of the sheet would call equal."""
    if a in (None, "") or b in (None, ""):
        return a in (None, "") and b in (None, "")
    if isinstance(a, str) or isinstance(b, str):
        return str(a).strip().lower() == str(b).strip().lower()
    return abs(a - b) <= 1e-9 * max(1, abs(a), abs(b))


def near(a, b):
    if isinstance(a, str) or isinstance(b, str) or a is None or b is None:
        return same(a, b)
    return abs(a - b) <= max(OFF * abs(b), 1e-9)


class Table:
    def __init__(self, sheets, name=None):
        self.sheets = {s.name: s for s in sheets}
        if name and name not in self.sheets:
            raise ValueError("That sheet is not in the workbook.")
        self.sheet = self.sheets[name] if name else max(sheets, key=lambda s: len(s.formulas))
        s = self.sheet
        rows = sorted({r for _, r in s.values})
        if not rows:
            raise ValueError("This sheet is empty.")
        # The first row that is followed by a formula and holds only text is the header.
        first_formula = min((r for _, r in s.formulas), default=None)
        if first_formula is None:
            raise ValueError("This sheet has no formulas, so nothing in it was typed over.")
        above = [r for r in rows if r < first_formula]
        if not above:
            raise ValueError("The sheet needs one row of column names above the first formula.")
        self.head = above[-1] if len(above) == 1 else max(above, key=lambda r: (self._texts(r), r))
        self.letters = {}
        for c in s.columns:
            title = s.values.get((c, self.head))
            if title in (None, ""):
                continue
            title = " ".join(str(title).split())
            if title in self.letters:
                raise ValueError(f"Two columns are called \"{title}\". Give each its own name.")
            self.letters[title] = c
        self.titles = {c: t for t, c in self.letters.items()}
        self.rows = [r for r in rows if r > self.head and sum((c, r) in s.values for c in self.titles) >= 2]
        if len(self.rows) > 3000:
            raise ValueError("The sheet has more than 3,000 rows. Send a shorter period.")
        if not any(v not in (None, "") for v in (s.values.get(at) for at in s.formulas)):
            raise ValueError("The formulas in this file have no saved results. Open it in Excel, save it and load it again.")
        self.model = {}  # header -> (shape, formula, its home row)
        self.read = {}
        self.proof = 0  # untouched cells that this reader reproduced
        for title, c in self.letters.items():
            shapes = Counter(relative(s.formulas[c, r], r) for r in self.rows if (c, r) in s.formulas)
            if shapes and shapes.most_common(1)[0][1] >= max(3, 0.5 * len(self.rows)):
                shape = shapes.most_common(1)[0][0]
                home = next(r for r in self.rows if (c, r) in s.formulas and relative(s.formulas[c, r], r) == shape)
                self.model[title] = (shape, s.formulas[c, home], home)
        if not self.model:
            raise ValueError("No column of this sheet is mostly one formula, so typed-over cells cannot be told apart.")
        self.unread = {}
        for title in list(self.model):
            self._probe(title)
        if not self.model:
            raise ValueError("No formula column of this sheet can be read. " +
                             " ".join(f"Column {c}: {why}." for c, why in self.unread.items()))
        self.base = {t: {r: self._formula(t, r, self._raw(r)) for r in self.rows} for t in self.model}
        self.masks = {}
        self.running = Lock()  # the formula readers hold the row they work on, and the sample is shared by all visitors

    def _texts(self, row):
        return sum(isinstance(self.sheet.values.get((c, row)), str) for c in self.sheet.columns)

    def _probe(self, title):
        """Read the formula on untouched rows. A column it cannot reproduce is named and left out, never guessed."""
        shape, _, _ = self.model[title]
        c, good, bad = self.letters[title], 0, 0
        try:
            for r in self.rows:
                if (c, r) in self.sheet.formulas and relative(self.sheet.formulas[c, r], r) == shape:
                    if same(self._formula(title, r, self._raw(r)), self.sheet.values.get((c, r))):
                        good += 1
                    else:
                        bad += 1
            problem = None if bad == 0 else f"{bad} of {good + bad} untouched cells come out differently here"
        except Unsupported as e:
            problem = f"it uses {e}"
        if problem:
            self.unread[title] = problem
            del self.model[title]
        else:
            self.proof += good

    def _raw(self, row):
        return lambda title: self.sheet.values.get((self.letters[title], row))

    def _formula(self, title, row, own):
        """Work out the column's formula on a row; cells of that row come from own(title), all others as saved."""
        _, text, home = self.model[title]

        def cell(sheet, col, r):
            if sheet and sheet not in self.sheets:
                raise Unsupported(f"the sheet \"{sheet}\", which is not in the file")
            s = self.sheets[sheet] if sheet else self.sheet
            if s is self.sheet and r == row and col in self.titles:
                return own(self.titles[col])
            return s.values.get((col, r))
        if title not in self.read:
            self.read[title] = Formula(text)
        return self.read[title].value(cell, lambda s: (self.sheets[s] if s else self.sheet).last_row, row - home)

    def depends(self, title):
        """Every column whose value flows into this one on the same row."""
        out, todo = set(), [title]
        while todo:
            t = todo.pop()
            if t in out or t not in self.model:
                out.add(t)
                continue
            out.add(t)
            _, text, home = self.model[t]
            todo += [self.titles[c] for s, c, r in refs(text)
                     if s in ("", self.sheet.name) and r == home and c in self.titles]
        return out

    def usable(self, target):
        """Columns a rule for the target may look at: none that is worked out from the target itself."""
        return [t for t in self.letters if t != target and target not in self.depends(t)]

    def overrides(self):
        """Cells of a formula column whose value differs from what the formula gives with the saved row."""
        out = []
        for title in self.model:
            for r in self.rows:
                have = self.sheet.values.get((self.letters[title], r))
                want = self.base[title][r]
                if not same(have, want):
                    out.append({"row": r, "column": title, "typed": have, "formula": want})
        return out

    def run(self, inputs, rules, row):
        """The sheet as an app: formulas in order, then the first rule of each column that applies."""
        done, trace, busy = {}, [], set()

        def own(title):
            if title in done:
                return done[title]
            if title not in self.model:
                return inputs(title)
            if title in busy:
                raise ValueError(f"\"{title}\" would depend on itself with these rules.")
            busy.add(title)
            value = base = self._formula(title, row, own)
            hits = [i for i, rule in enumerate(rules) if rule.target == title and holds(rule, own)]
            if hits:
                value = apply(rules[hits[0]], base)
                trace.append({"column": title, "formula": base, "value": value, "rule": hits[0], "also": hits[1:]})
            busy.discard(title)
            done[title] = value
            return value
        with self.running:
            return {t: own(t) for t in self.model}, trace

    def check_rules(self, rules):
        for rule in rules:
            if rule.target not in self.model:
                raise ValueError(f"\"{rule.target}\" is not a formula column of this sheet.")
            if not rule.when:
                raise ValueError("A rule needs at least one condition.")
            allowed = self.usable(rule.target)
            for title, op, value in rule.when:
                if title not in allowed:
                    raise ValueError(f"A rule for \"{rule.target}\" cannot look at \"{title}\".")
                if op not in OPS or op != "is" and (isinstance(value, (str, bool)) or value is None):
                    raise ValueError("A condition is one of: is, from, below. The last two need a number.")
            if rule.effect not in ("set", "times", "plus") or rule.effect != "set" and (
                    isinstance(rule.value, (str, bool)) or rule.value is None):
                raise ValueError("An effect is one of: set, times, plus. The last two need a number.")
            if rule.effect != "set" and not self.is_number(rule.target):
                raise ValueError(f"\"{rule.target}\" holds words, so a rule can only set it.")

    def kept(self, title, row):
        return self.sheet.values.get((self.letters[title], row))

    def is_number(self, title):
        values = [v for r in self.rows if (v := self.kept(title, r)) not in (None, "")]
        return bool(values) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values)

    def where(self, condition):
        """Rows of the history a condition holds for, judged on what the sheet shows."""
        if condition not in self.masks:
            if len(self.masks) > 2000:  # the sample stays in memory, so what visitors type must not pile up
                self.masks = {}
            rule = Rule("", (condition,), "set", None)
            rows = self.masks[condition] = frozenset(r for r in self.rows if holds(rule, self._raw(r)))
            return rows
        return self.masks[condition]

    def hits(self, rule):
        return frozenset.intersection(*(self.where(tuple(w)) for w in rule.when))

    def replay(self, rules):
        """Give every saved row to the app and compare with what people really kept.

        Each column is judged with the kept values of the columns before it, so one odd price is one difference
        and not three.
        """
        hits = [self.hits(rule) for rule in rules]
        wrong, used, both = {}, [0] * len(rules), set()
        for title in self.model:
            mine = [i for i, rule in enumerate(rules) if rule.target == title]
            for r in self.rows:
                fit = [i for i in mine if r in hits[i]]
                have, value = self.kept(title, r), self.base[title][r]
                if fit:
                    used[fit[0]] += 1
                    value = apply(rules[fit[0]], value)
                    if len(fit) > 1:
                        both.add(r)
                if not (near if fit else same)(have, value):
                    wrong.setdefault(r, []).append({"column": title, "kept": have, "app": value})
        return {"wrong": [{"row": r, "gaps": wrong[r]} for r in sorted(wrong)], "used": used, "both": sorted(both),
                "right": len(self.rows) - len(wrong)}


def holds(rule, own):
    for title, op, value in rule.when:
        have = own(title)
        if op == "is":
            if not same(have, value):
                return False
        elif isinstance(have, (str, bool)) or have is None or (have < value if op == "from" else have >= value):
            return False
    return True


def apply(rule, base):
    if rule.effect == "set" or isinstance(base, str):
        return rule.value
    base = number(base)
    out = base * rule.value if rule.effect == "times" else base + rule.value
    # Keep whole numbers whole when the formula gives whole numbers: the sheet rounds, so the app rounds.
    return round(out) if isinstance(base, int) else round(out, 6)

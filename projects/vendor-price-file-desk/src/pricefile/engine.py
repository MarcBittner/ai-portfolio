"""Works out what a price file means, what it would do to the store, and which rows must wait.

Nothing here touches the database: the same function serves the preview, the load and the tests.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from statistics import median

from .grid import Grid, money

CENT = Decimal("0.01")
CARTON_HEADER = re.compile(r"(?i)carton|ctn|case ?(pack|qty)|pack (qty|size)|per box|master pack")
MAP_HEADER = re.compile(r"(?i)\bi?map\b|\bumrp\b|minimum adv")
NAME_HEADER = re.compile(r"(?i)descr|name|title")


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    collection: str
    cost: Decimal
    freight: Decimal
    map: Decimal | None
    price: Decimal
    units30: int


@dataclass(frozen=True)
class Terms:
    """How this store turns a vendor's cost into a price."""

    markup: Decimal
    sales: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Saved:
    """What the last loaded file taught us about this vendor."""

    cost: str = ""
    basis: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Limits:
    move: float = 25
    margin: float = 25


@dataclass(frozen=True)
class Steps:
    file_cost: Decimal
    carton: int
    cost: Decimal
    freight: Decimal
    landed: Decimal
    markup: Decimal
    marked: Decimal
    map: Decimal | None
    list: Decimal
    sale: int
    after_sale: Decimal
    price: Decimal
    margin: Decimal


@dataclass
class Row:
    line: int
    sku: str
    file_sku: str
    name: str
    collection: str
    state: str
    reason: str = ""
    note: str = ""
    old_cost: Decimal | None = None
    cost: Decimal | None = None
    old_price: Decimal | None = None
    price: Decimal | None = None
    map: Decimal | None = None
    units30: int = 0
    typed: bool = False
    steps: Steps | None = None


@dataclass
class Column:
    name: str
    rows: int
    same: int
    median: Decimal
    examples: list[str]
    sales30_gap: Decimal | None = None
    up: int = 0
    down: int = 0


@dataclass
class CartonGroup:
    size: str
    rows: int
    per_carton: int
    each: int
    recommended: str
    example: str


@dataclass
class Question:
    id: str
    open: bool
    by: str
    answer: str | dict[str, str]
    recommended: str | dict[str, str]
    columns: list[Column] = field(default_factory=list)
    examples: list[dict[str, str]] = field(default_factory=list)
    singles: bool = False  # the cost columns were compared on the rows that are not in cartons
    cartons: list[CartonGroup] = field(default_factory=list)
    saved: str = ""
    collections: list[str] = field(default_factory=list)
    named: int = 0
    unexplained: int = 0
    still_listed: list[str] = field(default_factory=list)


@dataclass
class Summary:
    up: int = 0
    down: int = 0
    cost_only: int = 0
    same: int = 0
    held: int = 0
    missing: int = 0
    stop: int = 0
    new: int = 0
    repaired: int = 0
    margin30_loaded: Decimal = Decimal(0)
    margin30_waiting: Decimal = Decimal(0)

    @property
    def writes(self) -> int:
        return self.up + self.down + self.cost_only + self.stop


@dataclass
class Check:
    header_line: int
    sku_column: str
    carton_column: str
    map_column: str
    typical: Decimal
    questions: list[Question]
    rows: list[Row]
    summary: Summary
    ask_vendor: str

    @property
    def ready(self) -> bool:
        return not any(q.open for q in self.questions)


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def up_to_nine(value: Decimal) -> Decimal:
    """The next whole dollar that ends in 9: 189 stays 189, 189.01 becomes 199."""
    return ((value + 1) / 10).to_integral_value(ROUND_CEILING) * 10 - 1


def price_steps(
    file_cost: Decimal, carton: int, freight: Decimal, floor: Decimal | None, collection: str, terms: Terms
) -> Steps:
    cost = cents(file_cost / carton)
    landed = cost + freight
    marked = cents(landed * terms.markup)
    listed = up_to_nine(max(marked, floor or Decimal(0)))
    sale = terms.sales.get(collection, 0)
    after_sale = cents(listed * (100 - sale) / 100)
    price = up_to_nine(max(after_sale, floor or Decimal(0))) if sale else listed
    margin = ((price - landed) / price * 100).quantize(Decimal("0.1"), ROUND_HALF_UP)
    return Steps(file_cost, carton, cost, freight, landed, terms.markup, marked, floor, listed, sale, after_sale,
                 price, margin)


# --- Finding the columns -------------------------------------------------------------------------------------------


def _number_key(sku: str) -> Decimal | None:
    """The number a spreadsheet would see in a SKU: 0048213 and 48213 share one, so do 12E04 and 1.20E+05."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(?:E\+?(\d{1,2}))?", sku)
    return Decimal(m[1]).scaleb(int(m[2] or 0)).normalize() if m and len(sku) <= 30 else None


def _could_be_rewritten(sku: str) -> bool:
    return bool(re.fullmatch(r"[1-9]\d*|\d(\.\d+)?E\+\d+", sku))


class SkuIndex:
    def __init__(self, catalog: Iterable[Product]) -> None:
        self.by_sku = {p.sku.upper(): p for p in catalog}
        self.by_number: dict[Decimal, list[Product]] = defaultdict(list)
        for p in self.by_sku.values():
            key = _number_key(p.sku.upper())
            if key is not None:
                self.by_number[key].append(p)

    def find(self, text: str, in_file: set[str]) -> list[Product]:
        """One product, several that the text could stand for, or none."""
        sku = text.upper()
        exact = self.by_sku.get(sku)
        if not _could_be_rewritten(sku):
            return [exact] if exact else []
        key = _number_key(sku)
        twins = [p for p in self.by_number.get(key, []) if p is not exact] if key is not None else []
        if exact:
            return [exact, *(p for p in twins if p.sku.upper() not in in_file)]
        return twins


def _header_line(grid: Grid) -> int:
    """The first row that is mostly words and is followed by a row with an amount in it."""
    width = Counter(sum(bool(c) for c in r) for r in grid).most_common(1)[0][0]
    for i, row in enumerate(grid[:25]):
        cells = [c for c in row if c]
        words = [c for c in cells if money(c) is None]
        if len(cells) >= max(1, width * 0.6) and len(words) == len(cells) and i + 1 < len(grid):
            return i
    raise ValueError("No header row was found. The first rows must name the columns.")


def _unique(names: list[str]) -> list[str]:
    seen: Counter[str] = Counter()
    out = []
    for i, n in enumerate(names):
        n = n or f"Column {i + 1}"
        seen[n.lower()] += 1
        out.append(n if seen[n.lower()] == 1 else f"{n} ({seen[n.lower()]})")
    return out


@dataclass
class _Line:
    number: int
    cells: list[str]
    file_sku: str
    found: list[Product]


class _File:
    def __init__(self, grid: Grid, catalog: list[Product]) -> None:
        if not grid:
            raise ValueError("The file is empty.")
        at = _header_line(grid)
        self.header_line = at + 1
        self.names = _unique(grid[at])
        body = grid[at + 1:]
        index = SkuIndex(catalog)
        hits = []
        for c in range(len(self.names)):
            values = {r[c].upper() for r in body if r[c]}
            hits.append(sum(bool(index.find(v, values)) for v in values))
        self.sku_at = max(range(len(hits)), key=hits.__getitem__)
        if not hits[self.sku_at]:
            raise ValueError("No column holds a SKU that we carry from this vendor.")
        values = {r[self.sku_at].upper() for r in body if r[self.sku_at]}
        self.lines = [
            _Line(at + 2 + i, r, r[self.sku_at], index.find(r[self.sku_at], values))
            for i, r in enumerate(body) if r[self.sku_at]
        ]
        self.known = [(ln, ln.found[0]) for ln in self.lines if len(ln.found) == 1]
        self.carton_at = self._carton()
        self.name_at = next((i for i, n in enumerate(self.names) if NAME_HEADER.search(n) and i != self.sku_at), None)
        self.map_at = self._map()

    def _carton(self) -> int | None:
        for i, n in enumerate(self.names):
            values = [ln.cells[i] for ln in self.lines if ln.cells[i]]
            if i != self.sku_at and CARTON_HEADER.search(n) and values:
                whole = sum(bool(re.fullmatch(r"[1-9]\d{0,2}", v)) for v in values)
                if whole >= 0.8 * len(values):
                    return i
        return None

    def _map(self) -> int | None:
        def distance(i: int) -> float:
            ratios = [float(v / p.map) for ln, p in self.known if p.map and (v := money(ln.cells[i]))]
            return abs(median(ratios) - 1) if ratios else 9.0

        named = [i for i, n in enumerate(self.names) if MAP_HEADER.search(n)]
        return min(named, key=distance) if named else None

    def carton(self, line: _Line) -> int | None:
        """1 when the file has no carton column, None when the cell cannot be read."""
        if self.carton_at is None:
            return 1
        text = line.cells[self.carton_at]
        return int(text) if re.fullmatch(r"[1-9]\d{0,2}", text) else None

    def cost_columns(self) -> list[Column]:
        self.singles = [(ln, p) for ln, p in self.known if self.carton(ln) == 1]
        pairs = self.singles if len(self.singles) >= 3 else self.known
        out = []
        for i, name in enumerate(self.names):
            if i in (self.sku_at, self.carton_at, self.map_at):
                continue
            both = [(v, p) for ln, p in pairs if (v := money(ln.cells[i]))]
            if len(both) < max(1, len(pairs) / 2):
                continue
            middle = median(v / p.cost for v, p in both)
            if not Decimal("0.05") <= middle <= 20:  # a barcode or a count, not a price
                continue
            ratio = Decimal(middle).quantize(Decimal("0.001"), ROUND_HALF_UP)
            out.append(Column(name, len(both), sum(v == p.cost for v, p in both), ratio, []))
        if not out:
            raise ValueError("No column holds a price for the SKUs we carry. A cost column is needed.")
        return out


# --- The three questions -------------------------------------------------------------------------------------------


def _fits(c: Column) -> bool:
    return Decimal("0.85") <= c.median <= Decimal("1.15")


def _cost_question(columns: list[Column], saved: Saved, answer: str | None) -> Question:
    """Costs that did not move at all identify a column better than a small average change does."""
    likely = [c for c in columns if Decimal("0.5") <= c.median <= 2] or columns
    best = max(likely, key=lambda c: (c.same if c.same >= 2 else 0, -abs(c.median - 1)))
    names = {c.name: c for c in columns}
    if answer is not None and answer not in names:
        raise ValueError(f'There is no column with prices called "{answer}".')
    known = names.get(saved.cost)
    trusted = known is not None and _fits(known) and best.same <= 2 * known.same + 2
    if answer is not None:
        return Question("cost", False, "you", answer, best.name, columns, saved=saved.cost)
    if trusted:
        return Question("cost", False, "last file", saved.cost, saved.cost, columns, saved=saved.cost)
    return Question("cost", True, "", best.name, best.name, columns, saved=saved.cost)


def _carton_question(
    file: _File, cost_at: int, typical: Decimal, saved: Saved, answer: dict[str, str] | None
) -> Question | None:
    ratios: dict[int, list[tuple[Decimal, str]]] = defaultdict(list)
    for ln, p in file.known:
        size = file.carton(ln)
        value = money(ln.cells[cost_at])
        if size and size > 1 and value:
            text = f"{p.sku}: {p.cost} each last month, {value} now, {value / p.cost:.2f} times"
            ratios[size].append((value / p.cost / typical, text))
    groups = []
    for size, found in sorted(ratios.items()):
        per_carton = sum(abs(r / size - 1) <= Decimal("0.15") for r, _ in found)
        each = sum(abs(r - 1) <= Decimal("0.25") for r, _ in found)
        middle = sorted(found)[len(found) // 2][1]
        groups.append(CartonGroup(str(size), len(found), per_carton, each,
                                  "carton" if per_carton > each else "each", middle))
    if not groups:
        return None
    advice = {g.size: g.recommended for g in groups}
    if answer is not None:
        return Question("carton", False, "you", {s: answer.get(s, a) for s, a in advice.items()}, advice,
                        cartons=groups)
    trusted = all(saved.basis.get(s) == a for s, a in advice.items())
    return Question("carton", not trusted, "last file" if trusted else "", advice, advice, cartons=groups)


# --- The rows ------------------------------------------------------------------------------------------------------


def _rows(
    file: _File, catalog: list[Product], terms: Terms, limits: Limits, cost_at: int, typical: Decimal,
    basis: dict[str, str], typed: dict[str, Decimal], ended: set[str], stop: bool,
) -> list[Row]:
    rows: list[Row] = []
    by_sku: dict[str, list[_Line]] = defaultdict(list)
    for ln in file.lines:
        if len(ln.found) == 1:
            by_sku[ln.found[0].sku].append(ln)
            continue
        name = ln.cells[file.name_at] if file.name_at is not None else ""
        if ln.found or re.fullmatch(r"\d(\.\d+)?E\+\d+", ln.file_sku.upper()):
            fits = " or ".join(p.sku for p in ln.found) or "none of our SKUs"
            rows.append(Row(ln.number, ln.file_sku, ln.file_sku, name, "", "hold", "sku_unclear",
                            f"The spreadsheet rewrote this SKU as a number. It could be {fits}."))
        else:
            rows.append(Row(ln.number, ln.file_sku, ln.file_sku, name, "", "new",
                            note="We do not carry this SKU, so there is no price to change."))
    maybe = {p.sku: ln.file_sku for ln in file.lines if len(ln.found) > 1 for p in ln.found}
    for p in catalog:
        lines = by_sku.get(p.sku)
        if not lines and p.sku in maybe:
            rows.append(Row(0, p.sku, "", p.name, p.collection, "missing", "maybe",
                            f"The file may hold it as {maybe[p.sku]}.", p.cost, p.cost, p.price, p.price, p.map,
                            p.units30))
            continue
        if not lines:
            gone = p.collection in ended
            state = "stop" if gone and stop else "missing"
            note = "The vendor's email ends this collection." if gone else "Not in the file. Nothing says why."
            rows.append(Row(0, p.sku, "", p.name, p.collection, state, "named" if gone else "unexplained", note,
                            p.cost, p.cost, p.price, p.price, p.map, p.units30))
            continue
        rows.append(_priced(file, p, lines, terms, limits, cost_at, typical, basis, typed.get(p.sku)))
    return rows


def _priced(
    file: _File, p: Product, lines: list[_Line], terms: Terms, limits: Limits, cost_at: int, typical: Decimal,
    basis: dict[str, str], typed: Decimal | None,
) -> Row:
    ln = lines[0]
    row = Row(ln.number, p.sku, ln.file_sku, p.name, p.collection, "hold", "", "", p.cost, None, p.price, p.price,
              p.map, p.units30, typed is not None)

    def hold(reason: str, note: str) -> Row:
        row.reason, row.note, row.price = reason, note, p.price
        return row

    where = " and ".join(str(x.number) for x in lines)
    values = {money(x.cells[cost_at]) for x in lines}
    texts = ", ".join(x.cells[cost_at] or "blank" for x in lines)
    size = file.carton(ln)
    if typed is not None:
        value, size = typed, 1
    else:
        if len(values) > 1:
            return hold("two_costs", f"Lines {where} give this SKU different costs: {texts}.")
        found = values.pop()
        if found is None:
            return hold("no_cost", f'The cost cell reads "{texts}".')
        if len({file.carton(x) for x in lines}) > 1:
            return hold("two_cartons", f"Lines {where} give this SKU different carton quantities.")
        if size is None:
            return hold("no_carton", "The carton quantity cannot be read, so the cost of one is unknown.")
        value, size = found, size if basis.get(str(size)) == "carton" else 1
    if file.map_at is not None and len({money(x.cells[file.map_at]) for x in lines}) > 1:
        return hold("two_maps", f"Lines {where} give this SKU different MAPs.")
    floor = p.map
    if file.map_at is not None and (seen := money(ln.cells[file.map_at])):
        floor = seen
    steps = price_steps(value, size, p.freight, floor, p.collection, terms)
    row.cost, row.map, row.steps = steps.cost, floor, steps
    if steps.cost <= 0:
        return hold("no_cost", "The cost of one comes to less than a cent.")
    if typed is None and steps.cost != p.cost:
        off = abs(steps.cost / p.cost / typical - 1) * 100
        if off > Decimal(str(limits.move)):
            return hold("cost_move", f"Cost goes from {p.cost} to {steps.cost}. The usual change in this file is "
                                     f"{(typical - 1) * 100:+.1f}%, and this row is {off:.0f}% away from it.")
    if floor and p.map and floor != p.map:
        off = abs(floor / p.map - 1) * 100
        if off > Decimal(str(limits.move)):
            return hold("map_move", f"MAP goes from {p.map} to {floor}, a change of {off:.0f}%.")
    if floor and not p.map:
        over = (floor / p.price - 1) * 100
        if over > Decimal(str(limits.move)):
            return hold("map_move", f"The file gives a MAP of {floor}. We had none, and this one is {over:.0f}% above "
                                    f"today's price of {p.price}.")
    changed = (steps.cost, floor, steps.price) != (p.cost, p.map, p.price)
    if changed and steps.margin < Decimal(str(limits.margin)):
        return hold("thin_margin", f"The new price of {steps.price} leaves {steps.margin}% margin.")
    row.state, row.price = ("change" if changed else "same"), steps.price
    return row


def _summary(rows: list[Row], catalog: dict[str, Product]) -> Summary:
    s = Summary()
    for r in rows:
        if r.state == "change":
            assert r.price is not None and r.old_price is not None and r.steps is not None
            s.up += r.price > r.old_price
            s.down += r.price < r.old_price
            s.cost_only += r.price == r.old_price
            s.margin30_loaded += r.units30 * (r.price - r.steps.landed)
            s.margin30_waiting += r.units30 * (r.old_price - r.steps.landed)
        s.same += r.state == "same"
        s.held += r.state == "hold"
        s.missing += r.state == "missing"
        s.stop += r.state == "stop"
        s.new += r.state == "new"
        s.repaired += bool(r.file_sku and r.sku in catalog and r.file_sku.upper() != r.sku.upper())
    return s


def _ask_vendor(rows: list[Row], still_listed: list[str]) -> str:
    out = []
    say = {
        "cost_move": "the cost on line {line} is far from the rest of the list. Is it right?",
        "map_move": "the MAP on line {line} is out of line. Is it right?",
        "two_maps": "the list has this SKU more than once with different MAPs. Which one holds?",
        "two_cartons": "the list has this SKU more than once with different carton quantities. Which one holds?",
        "two_costs": "the list has this SKU more than once with different costs. Which one holds?",
        "no_cost": "the cost on line {line} is not an amount. What is it?",
        "no_carton": "the carton quantity on line {line} cannot be read. What is it?",
        "sku_unclear": "line {line} shows a SKU that a spreadsheet has changed. Which item is it?",
    }
    for r in rows:
        if r.state == "hold" and r.reason in say:
            out.append(f"- {r.sku} {r.name}".rstrip() + ": " + say[r.reason].format(line=r.line))
    if still_listed:
        out.append(f"- Your email ends the collection, but the list still prices {', '.join(still_listed)}. "
                   "Are they still for sale?")
    gone: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        if r.state == "missing" and r.reason == "unexplained":
            gone[r.collection].append(r.sku)
    for name, skus in sorted(gone.items()):
        shown = ", ".join(skus[:8]) + (f" and {len(skus) - 8} more" if len(skus) > 8 else "")
        out.append(f"- {name}: {shown} {'is' if len(skus) == 1 else 'are'} not in the list. Discontinued or left out?")
    return "\n".join(["Hello, we have questions about the new price list:", *out, "Thank you."]) if out else ""


def check(
    grid: Grid, catalog: list[Product], terms: Terms, saved: Saved, *, answers: dict | None = None,
    typed: dict[str, Decimal] | None = None, limits: Limits | None = None, ended: Iterable[str] = (),
) -> Check:
    answers, typed, limits, ended = answers or {}, typed or {}, limits or Limits(), set(ended)
    file = _File(grid, catalog)
    columns = file.cost_columns()
    cost_q = _cost_question(columns, saved, answers.get("cost"))

    def run(name: str) -> tuple[Decimal, Question | None, list[Row]]:
        at = file.names.index(name)
        middle = next(c.median for c in columns if c.name == name)
        # A column far from last month's cost sets no norm of its own: every row in it is then out of line.
        typical = middle if Decimal("0.75") <= middle <= Decimal("1.35") else Decimal(1)
        carton_q = _carton_question(file, at, typical, saved, answers.get("carton"))
        basis = carton_q.answer if carton_q and isinstance(carton_q.answer, dict) else {}
        return typical, carton_q, _rows(file, catalog, terms, limits, at, typical, basis, typed, ended,
                                        answers.get("missing", "stop") == "stop")

    assert isinstance(cost_q.answer, str)
    typical, carton_q, rows = run(cost_q.answer)
    chosen = {r.sku: r.price for r in rows if r.price is not None and r.line}
    in_play = sorted(columns, key=lambda c: abs(c.median - 1))[:3]
    for c in columns:
        c.examples = [ln.cells[file.names.index(c.name)] for ln, _ in file.known[:5]]
        if c not in in_play or not Decimal("0.5") <= c.median <= 2:
            continue
        other = rows if c.name == cost_q.answer else run(c.name)[2]
        priced = [r for r in other if r.price is not None and r.line and r.sku in chosen]
        c.up = sum(r.state == "change" and r.price > r.old_price for r in priced)
        c.down = sum(r.state == "change" and r.price < r.old_price for r in priced)
        c.sales30_gap = sum((r.units30 * (r.price - chosen[r.sku]) for r in priced), Decimal(0))
    cost_q.examples = _examples(file, columns)
    cost_q.singles = file.carton_at is not None and len(file.singles) >= 3

    questions = [cost_q]
    if carton_q:
        questions.append(carton_q)
    named = [r for r in rows if r.reason == "named"]
    listed = [p.sku for _, p in file.known if p.collection in ended]
    still_listed = sorted(set(listed))
    if named:
        answer = answers.get("missing")
        questions.append(Question(
            "missing", answer is None, "you" if answer else "", answer or "stop", "stop",
            collections=sorted({r.collection for r in named}), named=len(named),
            unexplained=sum(r.reason == "unexplained" for r in rows), still_listed=still_listed))

    order = {"hold": 0, "stop": 1, "change": 2, "missing": 3, "new": 4, "same": 5}
    rows.sort(key=lambda r: (order[r.state], r.line, r.sku))
    pick = lambda at: file.names[at] if at is not None else ""  # noqa: E731
    return Check(file.header_line, file.names[file.sku_at], pick(file.carton_at), pick(file.map_at), typical,
                 questions, rows, _summary(rows, {p.sku: p for p in catalog}),
                 _ask_vendor(rows, still_listed if named else []))


def _examples(file: _File, columns: list[Column]) -> list[dict[str, str]]:
    """Rows a buyer can check by eye: first where some column repeats last month's cost, then where none does."""
    singles = [(ln, p) for ln, p in file.known if file.carton(ln) == 1] or file.known
    at = [file.names.index(c.name) for c in columns]

    def repeats(pair: tuple[_Line, Product]) -> bool:
        return any(money(pair[0].cells[i]) == pair[1].cost for i in at)

    same = [x for x in singles if repeats(x)]
    moved = [x for x in singles if not repeats(x)]
    chosen = same[:: max(1, len(same) // 3)][:3] + moved[:: max(1, len(moved) // 2)][:2]
    return [{"sku": p.sku, "last": str(p.cost), **{c.name: ln.cells[i] for c, i in zip(columns, at, strict=True)}}
            for ln, p in chosen]


__all__ = ["Check", "Limits", "Product", "Saved", "Steps", "Terms", "check", "price_steps"]

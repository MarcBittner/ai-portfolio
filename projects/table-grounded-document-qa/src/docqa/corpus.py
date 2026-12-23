"""Invented operating reports as real PDFs, with the true answer to every question."""

import io
import random
from dataclasses import dataclass, field

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

PAGE_W, PAGE_H = letter
LEFT, RIGHT = 54.0, 558.0
ROW_H = 15.0

SITES = ["Northgate", "Riverside", "Elm Harbor", "Cedar Point", "Lakemont", "Stonefield", "Fairview", "Brookhaven",
         "Ashby Cross", "Juniper Flats", "Kestrel Ridge", "Oakmere", "Pinewater", "Quarry Lane", "Saltmarsh", "Thornbury",
         "Valehead", "Westbrook", "Yarrow Field", "Alder Run", "Birchmount", "Copperton", "Dunmore", "Eastvale",
         "Foxglove Park", "Glenrock", "Hollis Bay", "Ironbridge", "Larkspur", "Maple Hollow"]
COSTS = [("Salaries and wages", "staff pay"), ("Equipment leases", "rented machinery"), ("Utilities", "power and water"),
         ("Freight and courier", "shipping spend"), ("Software licences", "application subscriptions"),
         ("Repairs and upkeep", "maintenance"), ("Insurance premiums", "cover costs"), ("Travel and lodging", "trip expenses"),
         ("Professional fees", "outside advisers"), ("Waste disposal", "refuse removal")]
ORGS = ["Harbor Lane Logistics", "Meridian Field Services", "Quillon Care Group", "Ferrow Materials", "Stanmore Utilities"]
QUARTERS = ["Q1", "Q2"]


@dataclass
class Question:
    text: str
    kind: str
    answer: float | None
    page: int | None = None


@dataclass
class Document:
    doc_id: str
    title: str
    pdf: bytes
    questions: list[Question]
    roles: list[tuple[int, str, str]] = field(default_factory=list)


class _Writer:
    def __init__(self, unseen: bool = False) -> None:
        self.font = ("Times-Roman", "Times-Bold") if unseen else ("Helvetica", "Helvetica-Bold")
        self.row_h = 19.0 if unseen else ROW_H
        self.grow = 0.7 if unseen else 0.0
        self.buf = io.BytesIO()
        self.c = canvas.Canvas(self.buf, pagesize=letter, invariant=1)
        self.page = 1
        self.y = PAGE_H - 60
        self.roles: list[tuple[int, str, str]] = []

    def new_page(self) -> None:
        self.c.showPage()
        self.page += 1
        self.y = PAGE_H - 60

    def note_role(self, role: str, first: str) -> None:
        self.roles.append((self.page, first, role))

    def line(self, text: str, role: str, size: float = 10, bold: bool = False, gap: float = ROW_H, x: float = LEFT) -> None:
        self.c.setFont(self.font[bold], size)
        self.c.drawString(x, self.y, text)
        self.note_role(role, text)
        self.y -= gap

    def row(self, label: str, cells: list[str], xs: list[float], role: str, bold: bool = False, indent: float = 0) -> None:
        self.c.setFont(self.font[bold], 9.5 + self.grow)
        if label:
            self.c.drawString(LEFT + indent, self.y, label)
        for text, x in zip(cells, xs):
            if text:
                self.c.drawRightString(x, self.y, text)
        self.note_role(role, label or next(t for t in cells if t))
        self.y -= self.row_h

    def rule(self) -> None:
        self.c.setLineWidth(0.5)
        self.c.line(LEFT, self.y + self.row_h - 4, RIGHT, self.y + self.row_h - 4)

    def done(self) -> bytes:
        self.c.save()
        return self.buf.getvalue()


def _money(v: float) -> str:
    return f"{v:,.0f}"


def make_document(seed: int, unseen: bool = False) -> Document:
    """`unseen` changes font, type size, row spacing and the totals label; the line model never trains on it."""
    rng = random.Random(seed)
    org = rng.choice(ORGS)
    year = rng.choice([2024, 2025])
    bold_header = rng.random() < 0.6
    ruled = rng.random() < 0.6
    total_word = rng.choice(["Total", "Total", "All sites", "Combined"])
    if unseen:
        total_word = rng.choice(["Network", "Group result"])
    thousands = rng.random() < 0.7
    scale = 1000 if thousands else 1
    w = _Writer(unseen)
    title = f"{org}: operating report, first half {year}"
    units_line = "Amounts in US dollars."
    if thousands:
        units_line = "Amounts in thousands of US dollars."
    w.line(title, "heading", 14, True, 24)
    w.line("This report covers site revenue, operating costs and headcount for the period.", "prose")
    w.line("Figures are unaudited. Sites are listed in the order they opened.", "prose")
    satisfaction = rng.randint(71, 94)
    w.line(f"The customer satisfaction score for the half was {satisfaction} points out of 100.", "prose", gap=26)

    # Table 1: two-level header, may run on to page 2.
    n_sites = rng.choice([14, 18, 22, 26]) if rng.random() < 0.6 else rng.randint(8, 12)
    sites = rng.sample(SITES, n_sites)
    xs = [288.0, 378.0, 468.0, 556.0]
    w.line("Table 1. Revenue and margin by site", "heading", 11, True, 16)
    w.line(units_line, "note", 8.5, gap=20)

    def head1() -> None:
        w.c.setFont(w.font[bold_header], 9.5 + w.grow)
        w.c.drawCentredString((xs[0] + xs[1]) / 2 - 25, w.y, "Revenue")
        w.c.drawCentredString((xs[2] + xs[3]) / 2 - 25, w.y, "Gross margin")
        w.note_role("header", "Revenue")
        w.y -= w.row_h
        w.row("Site", ["Q1", "Q2", "Q1", "Q2"], xs, "header", bold_header)
        if ruled:
            w.rule()

    head1()
    rev, pages = {}, {}
    repeat_header = rng.random() < 0.4
    break_at = rng.randint(5, n_sites - 3)
    for i, s in enumerate(sites):
        if i == break_at and n_sites > 12:
            w.line("Continued on the next page.", "note", 8.5)
            w.new_page()
            if repeat_header:
                head1()
        v = [rng.randint(210, 980), rng.randint(210, 980), rng.randint(40, 190), rng.randint(40, 190)]
        rev[s], pages[s] = v, w.page
        w.row(s, [_money(x) for x in v], xs, "data")
    totals = [sum(rev[s][k] for s in sites) for k in range(4)]
    total_page = w.page
    if ruled:
        w.rule()
    w.row(total_word, [_money(x) for x in totals], xs, "total", bold_header)
    w.y -= 14

    # Table 2: cost lines with a footnoted row.
    if w.y < 300:
        w.new_page()
    costs = rng.sample(COSTS, 6)
    xs2 = [378.0, 468.0, 556.0]
    w.line("Table 2. Operating costs", "heading", 11, True, 16)
    w.line(units_line, "note", 8.5, gap=20)
    w.row("Cost line", [f"Q1 {year}", f"Q2 {year}", "Budget"], xs2, "header", bold_header)
    if ruled:
        w.rule()
    cost = {}
    starred = rng.randrange(6)
    for i, (name, _) in enumerate(costs):
        v = [rng.randint(35, 640) for _ in range(3)]
        cost[name], pages[name] = v, w.page
        w.row(name + (" *" if i == starred else ""), [_money(x) for x in v], xs2, "data")
    cost_page = w.page
    if ruled:
        w.rule()
    w.row(total_word, [_money(sum(cost[n][k] for n, _ in costs)) for k in range(3)], xs2, "total", bold_header)
    w.line("* Q1 restated after a supplier credit was booked late.", "note", 8, gap=28)

    # Table 3: counts, never in thousands.
    if w.y < 160:
        w.new_page()
    w.line("Table 3. Headcount at period end", "heading", 11, True, 18)
    xs3 = [378.0, 468.0]
    w.row("Function", ["Permanent", "Contract"], xs3, "header", bold_header)
    if ruled:
        w.rule()
    heads = {}
    for name in rng.sample(["Field operations", "Customer support", "Engineering", "Finance", "Dispatch", "Warehouse"], 4):
        heads[name] = [rng.randint(12, 260), rng.randint(3, 60)]
        pages[name] = w.page
        w.row(name, [_money(x) for x in heads[name]], xs3, "data")
    w.y -= 12
    w.line("Prepared by the reporting team for internal review.", "prose")

    q: list[Question] = []
    cont = [s for s in sites if pages[s] > 1] if n_sites > 12 else []
    first = [s for s in sites if pages[s] == 1]
    for s in rng.sample(first, 2):
        k = rng.randrange(4)
        metric = "revenue" if k < 2 else "gross margin"
        q.append(Question(f"What was {QUARTERS[k % 2]} {metric} at {s}, in dollars?", "table lookup", rev[s][k] * scale, pages[s]))
    for s in rng.sample(cont, min(2, len(cont))):
        k = rng.randrange(4)
        metric = "revenue" if k < 2 else "gross margin"
        q.append(Question(f"What was {QUARTERS[k % 2]} {metric} at {s}, in dollars?", "row on a later page", rev[s][k] * scale,
                          pages[s]))
    a, b = rng.sample(sites, 2)
    q.append(Question(f"What is the difference in Q2 revenue between {a} and {b}, in dollars?", "two-cell calculation",
                      abs(rev[a][1] - rev[b][1]) * scale, pages[a]))
    k = rng.randrange(2)
    q.append(Question(f"What was total {QUARTERS[k]} revenue across all sites, in dollars?", "totals row", totals[k] * scale,
                      total_page))
    i = rng.randrange(6)
    q.append(Question(f"What was the budget for {costs[i][0].lower()}, in dollars?", "table lookup", cost[costs[i][0]][2] * scale,
                      cost_page))
    name = costs[starred][0]
    q.append(Question(f"What were {name.lower()} in Q1 {year}, in dollars?", "footnoted cell", cost[name][0] * scale, cost_page))
    fn = rng.choice(list(heads))
    q.append(Question(f"How many permanent staff were in {fn.lower()}?", "units differ by table", heads[fn][0], pages[fn]))
    name, other = rng.choice([c for c in costs if c[0] != costs[starred][0]])
    q.append(Question(f"What did we spend on {other} in Q2 {year}, in dollars?", "reworded row name", cost[name][1] * scale,
                      cost_page))
    q.append(Question("What was the customer satisfaction score for the half?", "answer in prose", satisfaction, 1))
    absent = rng.choice([s for s in SITES if s not in sites])
    q.append(Question(f"What was Q1 revenue at {absent}, in dollars?", "not in the document", None))
    q.append(Question(f"What was Q3 revenue at {rng.choice(sites)}, in dollars?", "not in the document", None))
    return Document(f"report-{seed}{'-u' if unseen else ''}", title, w.done(), q, w.roles)

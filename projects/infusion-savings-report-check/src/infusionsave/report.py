"""Turn the model output into the report for the shown employer and the count over the invented employers."""

from collections import defaultdict
from datetime import date, timedelta

import numpy as np

from infusionsave import ranges, world

PLACES = {11: "doctor's office or infusion center (code 11)", 12: "home (code 12)",
          19: "hospital outpatient department (code 19)", 22: "hospital outpatient department (code 22)"}
SEED = 2026


def day(d: date) -> str:
    return f"{d.day} {d:%B}" if d.year == 2026 else f"{d.day} {d:%B %Y}"


def money(cents: int, exact: bool = False) -> str:
    sign = "−" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:,.2f}" if exact else f"{sign}${round(abs(cents) / 100):,}"


def records(con, sql: str, args=()) -> list[dict]:
    cursor = con.execute(sql, args)
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


class Book:
    """What was known on one report day: every employer's infusions, and the delays and shares learned from them."""

    def __init__(self, con, asof: str):
        self.day = world.AS_OF[asof]
        self.rows = defaultdict(list)
        for row in records(con, "SELECT * FROM infusion_saving WHERE rep = ? ORDER BY member_id, due_day", [asof]):
            if row["due_day"] >= world.Q_START:
                self.rows[row["employer_id"]].append(row)
        self.survive = {}
        for name, places in (("hosp", "19, 22"), ("cheap", "11, 12")):
            lags = con.execute(
                f"SELECT date_diff('day', infusion_day, received_day), date_diff('day', infusion_day, ?::date) FROM claims "
                f"WHERE version = 1 AND pos IN ({places}) AND received_day <= ?", [self.day, self.day]).fetchnumpy()
            lag, seen = (np.asarray(v, dtype=int) for v in lags.values())
            self.survive[name] = ranges.still_to_come(lag, seen)
        finished = self.day - timedelta(days=180)
        shares = con.execute(
            "SELECT avg((n_hosp > 0 AND n_cheap = 0)::int), avg((n_hosp = 0 AND n_cheap > 0)::int), "
            "avg((n_hosp = 0 AND n_cheap = 0)::int), sum((n_hosp > 0 AND n_cheap > 0)::int) / sum((n_cheap > 0)::int) "
            "FROM infusion_saving WHERE rep = ? AND due_day <= ?", [asof, finished]).fetchone()
        self.h, self.c, self.m, self.both = (float(v) for v in shares)
        self.unit_price = dict(
            ((a, b), c) for a, b, c in con.execute(
                "SELECT member_id, medicine, arg_max(paid_cents / units, infusion_day) FROM live_claims "
                "WHERE rep = ? AND pos IN (11, 12) GROUP BY ALL", [asof]).fetchall())
        self.medicine_price = dict(
            ((a, b), c) for a, b, c in con.execute(
                "SELECT employer_id, medicine, sum(paid_cents) / sum(units) FROM live_claims JOIN members USING (member_id, medicine) "
                "WHERE rep = ? AND pos IN (11, 12) GROUP BY ALL", [asof]).fetchall())

    def still(self, name: str, age: int) -> float:
        return float(self.survive[name][min(max(age, 0), ranges.MAX_AGE)])

    def chances(self, row: dict) -> dict:
        age = (self.day - row["due_day"]).days
        s_h, s_c = self.still("hosp", age), self.still("cheap", age)
        hospital, center = ranges.chance_open(self.h, self.c, self.m, s_h, s_c)
        late = self.both * s_h
        return dict(age=age, s_h=s_h, s_c=s_c, hospital=hospital, center=center, second=late / (late + 1 - self.both))

    def usual_saving(self, row: dict) -> float:
        price = self.unit_price.get((row["member_id"], row["medicine"])) or self.medicine_price.get((row["employer_id"], row["medicine"]))
        return row["expected_cents"] - row["units"] * float(price) if price else 0.0

    def range(self, employer_id: int) -> tuple[float, float]:
        rows = self.rows[employer_id]
        order = {m: i for i, m in enumerate(sorted({r["member_id"] for r in rows}))}
        rng = np.random.default_rng([SEED, employer_id])
        saved = np.zeros(len(order))
        extra = np.zeros((len(order), ranges.DRAWS))
        wobble = {m: rng.uniform(-0.05, 0.05, ranges.DRAWS) for m in sorted({r["medicine"] for r in rows})}
        for row in rows:
            m = order[row["member_id"]]
            saved[m] += row["saving_cents"]
            if row["status"] == "open":
                extra[m] += (rng.random(ranges.DRAWS) < self.chances(row)["center"]) * self.usual_saving(row)
            elif row["status"] == "saved":
                extra[m] -= (rng.random(ranges.DRAWS) < self.chances(row)["second"]) * row["expected_cents"]
                if row["no_price_change"]:
                    extra[m] += wobble[row["medicine"]] * row["expected_cents"]
        low, high = ranges.member_range(saved, extra, seed=SEED + employer_id)
        figure = total(rows)
        return min(low, figure), max(high, figure)


def total(rows: list[dict]) -> int:
    return sum(r["saving_cents"] for r in rows)


def arithmetic(row: dict, book: Book) -> str:
    price = f"{row['units']} units × {money(round(float(row['base_cents'])), True)} (own hospital price before the move)"
    change = (f"× {row['factor']:.3f} (price change among {row['stayers']} members who stayed)" if not row["no_price_change"]
              else "× 1 (too few members stayed: no price change taken, range widened)")
    expected = f"{price} {change} = {money(row['expected_cents'], True)}"
    if row["status"] == "saved":
        return f"{expected}. Less {money(row['paid_cheap_cents'], True)} paid = {money(row['saving_cents'], True)} saved."
    if row["status"] == "open":
        c = book.chances(row)
        return (f"Would have cost: {expected}. Due {c['age']} days ago. In finished months {book.h:.0%} were billed by a hospital, "
                f"{book.c:.0%} by center or home, {book.m:.0%} never. At this age {c['s_h']:.0%} of hospital bills and {c['s_c']:.0%} of "
                f"center bills are still to come. Chance a hospital bill is coming: {book.h:.2f}×{c['s_h']:.2f} ÷ "
                f"({book.h:.2f}×{c['s_h']:.2f} + {book.c:.2f}×{c['s_c']:.2f} + {book.m:.2f}) = {c['hospital']:.0%}. Counted now: $0.00.")
    if row["n_cheap"] and row["n_hosp"]:
        return (f"Two places billed this infusion. The hospital was paid {money(row['paid_hosp_cents'], True)}, the center "
                f"{money(row['paid_cheap_cents'], True)}. The center's bill is extra cost: {money(row['saving_cents'], True)}.")
    if row["n_hosp"]:
        return f"The hospital was paid {money(row['paid_hosp_cents'], True)}. Nothing was saved: $0.00."
    return "The care team recorded this infusion as missed. A missed infusion is a patient without medicine, not money saved: $0.00."


def what(row: dict) -> str:
    if row["status"] == "saved":
        return f"Done at the {PLACES[row['pos_cheap']]}. Bill here {day(row['cheap_received'])}."
    if row["status"] == "open":
        return "Due, and no bill from anywhere yet."
    if row["n_hosp"] and row["n_cheap"]:
        return "Finished in hospital after a bad reaction. Both places were paid." if row["reaction"] else "Billed by both places. Both were paid."
    return "Given in the hospital after all." if row["n_hosp"] else "Known to be missed."


def since_october(now: list[dict], then: list[dict]) -> tuple[list[dict], list[dict]]:
    """Every cent of the difference to the October report, by cause, and the lines a person reads."""
    before = {(r["member_id"], r["due_day"]): r for r in then}
    kinds = {"new": "Infusions whose bill arrived since then", "late": "Late hospital bills",
             "corrected": "Center bills withdrawn and sent again", "price": "Hospital price change re-read as more bills came",
             "other": "Bills withdrawn and other changes"}
    sums, lines = dict.fromkeys(kinds, 0), []
    for row in now:
        old = before.get((row["member_id"], row["due_day"]))
        delta = row["saving_cents"] - (old["saving_cents"] if old else 0)
        if not delta:
            continue
        if row["n_hosp"] and not (old and old["n_hosp"]):
            kind = "late"
            reason = f"A hospital bill arrived on {day(row['hosp_received'])}. " + what(row)
        elif row["resent"] and not (old and old["resent"]):
            kind = "corrected"
            reason = (f"The center withdrew its bill and sent it again on {day(row['cheap_received'])} with more units "
                      f"({old['units'] if old else 0} then, {row['units']} now).")
        elif row["status"] == "saved" and not (old and old["status"] == "saved"):
            kind, reason = "new", ""
        elif old and old["status"] == row["status"] == "saved":
            kind, reason = "price", ""
        else:
            kind, reason = "other", what(row)
        sums[kind] += delta
        if reason:
            lines.append(dict(member=row["member_id"], due=day(row["due_day"]), reason=reason, cents=delta))
    return [dict(label=kinds[k], cents=v) for k, v in sums.items() if v], lines


def sentence(wait: str, cents: int, low: float, high: float) -> str:
    span = f"likely between {money(round(low))} and {money(round(high))}"
    if cents <= 0:
        return f"Do not claim a saving for July to September. So far the move cost {money(-cents)} more, {span}."
    if low <= 0:
        return f"Do not claim a saving for July to September yet: it is {money(cents)}, {span}."
    if wait in ("0", "1", "2"):
        return f"Early estimate, not final: {money(cents)} saved for July to September, {span}."
    return f"Say {money(cents)} for July to September, {span}."


def to_employer(wait: str, cents: int, low: float, high: float) -> str:
    if cents <= 0 or low <= 0:
        return "We cannot report a saving for July to September. We will write again when more bills are in."
    start = "This is an early estimate, not a final figure: " if wait in ("0", "1", "2") else ""
    return (f"{start}For July to September, moving infusions out of hospital departments saved your plan {money(cents)} "
            f"(likely {money(round(low))} to {money(round(high))}), before our fee. We will restate it if later bills change it.")


def employer_report(con, w: world.World, wait: str, book: Book, october: Book) -> dict:
    rows = book.rows[world.DEMO]
    low, high = book.range(world.DEMO)
    figure = total(rows)
    number = w.local_number
    groups = []
    for key, title, meaning in (
        ("saved", "Saved", "Took place at the cheaper place, and the bill is here."),
        ("open", "Still open", "Due, and no bill from anywhere yet. Counted as nothing."),
        ("not_saving", "Not a saving", "Given in hospital after all, or known to be missed."),
    ):
        mine = [r for r in rows if r["status"] == key]
        groups.append(dict(key=key, title=title, meaning=meaning, cents=total(mine), rows=[
            dict(member=number[r["member_id"]], medicine=r["medicine"], due=day(r["due_day"]), what=what(r), cents=r["saving_cents"],
                 math=arithmetic(r, book)) for r in mine]))
    said = book.day >= world.OCTOBER
    old = october.rows[world.DEMO]
    changes, lines = since_october(rows, old) if said else ([], [])
    for line in lines:
        line["member"] = number[line["member"]]
    by_member = defaultdict(int)
    for row in rows:
        by_member[row["member_id"]] += row["saving_cents"]
    top = sum(sorted(by_member.values(), reverse=True)[:3])
    open_rows = [r for r in rows if r["status"] == "open"]
    check = book.day + timedelta(days=7)
    while check.weekday() > 4:
        check += timedelta(days=1)
    if not open_rows:
        next_step = "No infusion is still open."
    else:
        next_step = (f"The care coordinator asks the places of treatment about the {len(open_rows)} open "
                     f"infusion{'s' if len(open_rows) != 1 else ''} by {check:%A} {day(check)}.")
    return dict(
        said_on=day(book.day), figure_cents=figure, low_cents=round(low), high_cents=round(high), sentence=sentence(wait, figure, low, high),
        to_employer=to_employer(wait, figure, low, high), ahead=book.day > world.TODAY,
        due=len(rows), groups=groups, changes=changes, lines=lines,
        october=dict(said_on=day(world.OCTOBER), cents=total(old), difference_cents=figure - total(old)) if said else None,
        top3_share=round(100 * top / figure) if figure > 0 else None, next_step=next_step)


def count(w: world.World, books: dict[str, Book], final: Book) -> dict:
    """Over the employers nothing was tuned on, per waiting time. The first half is never counted here."""
    size = defaultdict(int)
    for member in w.members:
        size[member["employer_id"]] += member["move_day"] is not None
    employers = range(w.employers // 2, w.employers)
    out = {}
    for wait, book in books.items():
        tally = dict(reports=0, outside=0, cut=0, taken_back_cents=0, unsaid_cents=0, claimed=0, no_saving=0)
        widths = {"small": [], "large": []}
        for e in employers:
            rows = book.rows[e]
            low, high = book.range(e)
            figure = total(rows)
            last = {(r["member_id"], r["due_day"]): r["saving_cents"] for r in final.rows[e]}
            truth = sum(v for (m, d), v in w.truth.items() if (m, d) in last)
            tally["reports"] += 1
            tally["outside"] += not low <= truth <= high
            tally["cut"] += figure > 0 and sum(last.values()) < 0.95 * figure
            for r in rows:
                gap = r["saving_cents"] - last[(r["member_id"], r["due_day"])]
                tally["taken_back_cents"] += max(gap, 0)
                tally["unsaid_cents"] += max(-gap, 0)
            if e in w.no_saving:
                tally["no_saving"] += 1
                tally["claimed"] += figure > 0 and low > 0
            if figure > 0:
                group = "small" if size[e] <= 12 else "large" if size[e] >= 40 else None
                if group:
                    widths[group].append((high - low) / figure)
        tally["days"] = (book.day - world.Q_END).days
        for group, values in widths.items():
            tally[f"{group}_width"] = round(100 * float(np.median(values))) if values else None
        out[wait] = tally
    return out


def assemble(con, w: world.World) -> dict:
    books = {wait: Book(con, f"w{wait}") for wait in world.WAITS}
    october, final = Book(con, "oct"), Book(con, "final")
    needs = sum(1 for m in w.members if m["employer_id"] == world.DEMO and m["needs_hospital"])
    moved = sum(1 for m in w.members if m["employer_id"] == world.DEMO and m["move_day"])
    return dict(
        moved=moved, needs_hospital=needs,
        waits={wait: employer_report(con, w, wait, books[wait], october) for wait in world.WAITS},
        count=count(w, books, final))

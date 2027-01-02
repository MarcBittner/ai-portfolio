"""One press: delete on a fresh copy, run the next night's load, then look again."""
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import catalog, find, second_look, world
from . import warehouse as wh_module

CHOICES = {"delete": "Delete the rows", "code": "Put a code in place of her name and email",
           "cut": "Keep the sale, cut the tie to the guest"}
PLACES = (("landing.ticket_shop_file", "Ticket shop's file, as received"),
          ("bronze.bronze_ticket_lines", "Our nightly copy of that file (bronze)"),
          ("silver.silver_ticket_sales", "Cleaned sales (silver)"),
          ("silver.silver_guests", "Guest list (silver)"),
          ("gold.gold_guest_sales", "Finished table the report reads (gold)"),
          ("service.guest_notes", "Guest services notes"),
          ("reporting.show_followups", "Show follow-up list"),
          ("extract.guest_sales", "Tableau report's own copy (the extract)"))
DEADLINE_DAYS = 45
LOOK_AGAIN_DAYS = 30
PERIODS = (("day", "strftime(bought_at, '%Y-%m-%d')"), ("week", "'week ' || strftime(bought_at, '%G-%V')"),
           ("month", "strftime(bought_at, '%Y-%m')"), ("any", "''"))
MIN_ORDERS = 5


@dataclass
class Result:
    request: dict
    choice: str
    status: str = "done"
    left: list = field(default_factory=list)
    before: dict = field(default_factory=dict)
    after: dict = field(default_factory=dict)
    falls: dict = field(default_factory=dict)
    places: list = field(default_factory=list)
    found_places: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    changed: set = field(default_factory=set)
    kept: list = field(default_factory=list)
    locked: list = field(default_factory=list)
    stopped: int = 0
    extract_after_incremental: int = 0
    extract_after_full: int = 0
    sql: list = field(default_factory=list)
    original_file: list = field(default_factory=list)
    wh: object = None

    @property
    def wrong_person(self):
        want = self.request["expect"]
        return sorted(self.changed - set(want["lines"]) - set(want["notes"]) - set(want["followups"]))

    @property
    def last_day(self):
        return world.TODAY + timedelta(days=DEADLINE_DAYS)

    def record_rows(self):
        number = self.request["no"]
        rows = [(number, world.TODAY, "Request received", f"Choice: {CHOICES[self.choice]}"),
                (number, self.last_day, "Last day to answer",
                 f"{DEADLINE_DAYS} calendar days from the day of receipt")]
        if self.status in ("unverified", "person"):
            rows.append((number, world.TODAY, "Nothing deleted", " ".join(self.left) or "The request is not verified"))
        for p in self.places:
            rows.append((number, world.TODAY, p["label"], f"{p['done']} Second look: {p['second']}."))
        for why in self.left:
            if self.status == "person_part":
                rows.append((number, world.TODAY, "Left to a person", why))
        if self.places:
            rows.append((number, world.TODAY, "Stays: list of finished requests",
                         ("Keyed hashes, no name. Used only to stop old lines at the door. "
                          f"Lines stopped the next night: {self.stopped}.")))
        for row in self.locked:
            rows.append((number, world.TODAY, "Stays: locked open refund",
                         f"{row['reason']}. In no report. Look again {row['look_again']}."))
        if self.kept:
            rows.append((number, world.TODAY, "Stays: sales with no tie to a guest",
                         (f"Kept sales: {sum(r['sales'] for r in self.kept)}. Each holds only show, price type, number of"
                          " tickets and period of purchase")))
        if self.places:
            rows.append((number, world.TODAY, "Backups",
                         "Not changed. Waiting until they are restored or next used."))
            rows.append((number, world.TODAY, "Who must be told",
                         "The ticket shop. Not yet told: this page sends nothing."))
        return [tuple(str(v) for v in r) for r in rows]

    def record_csv(self):
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("request", "date", "step", "what"))
        writer.writerows(self.record_rows())
        return out.getvalue()


def _totals(wh):
    return dict(wh.rows("select show_id, tickets_sold from gold.gold_tickets_sold"))


def _returning(wh, month):
    got = wh.rows("select returning_guests from gold.gold_returning_guests where month = ?", (month,))
    return got[0][0] if got else 0


def _marks(values):
    return ", ".join("?" * len(values))


def _untie(wh, ids):
    """Moves paid sales to rows with no tie. A period is coarsened until at least five orders share the row."""
    kept = []
    sales = wh.records(
        f"select show_id, price_type, tickets, line_id from bronze.bronze_ticket_lines where line_id in ({_marks(ids)})"
        " and price_type <> 'free' and status <> 'refunded' order by line_id", ids)
    for sale in sales:
        pieces = [sale["tickets"]]
        chosen = None
        while chosen is None:
            for level, expression in PERIODS:
                period = wh.rows(f"select {expression} from landing.ticket_shop_file where line_id = ?",
                                 (sale["line_id"],))[0][0]
                orders = wh.rows(
                    f"select count(distinct order_no) from landing.ticket_shop_file where show_id = ? "
                    f"and price_type = ? and tickets = ? and status <> 'refunded' and {expression} = ?",
                    (sale["show_id"], sale["price_type"], pieces[0], period))[0][0]
                if orders >= MIN_ORDERS:
                    chosen = (level, period)
                    break
            if chosen is None:
                if pieces[0] == 1:
                    raise ValueError("too few orders to keep this sale")
                # No group of this size is large enough: keep it as single tickets.
                pieces = [1] * sale["tickets"]
        for size in pieces:
            wh.run("insert into privacy.untied_sales values (?, ?, ?, ?)",
                   (sale["show_id"], sale["price_type"], size, chosen[1]))
        kept.append({"sales": 1, "show_id": sale["show_id"], "level": chosen[0], "period": chosen[1],
                     "tickets": sale["tickets"], "split": len(pieces) > 1})
    return kept


def _delete(wh, result, person, everywhere, faults):
    request, choice = result.request, result.choice
    ids = [line["line_id"] for line in person.lines]
    emails = sorted(person.emails | person.shared_emails)
    code = wh_module.code_for(request["email"] or emails[0]) if emails else None
    tables = ["landing.ticket_shop_file"]
    if "skip_bronze" not in faults:
        tables.insert(0, "bronze.bronze_ticket_lines")
    if ids:
        for line in person.lines:
            if line["status"] == "refund_open":
                wh.run("insert into privacy.locked_open_refunds values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (request["no"], line["order_no"], line["show_id"], line["price_type"], line["tickets"],
                        line["name"], line["email"], "A refund is open and needs the guest's details to be paid",
                        world.TODAY + timedelta(days=LOOK_AGAIN_DAYS)))
        if choice == "cut":
            result.kept = _untie(wh, ids)
        for table in tables:
            if choice == "code":
                wh.run(f"update {table} set name = ?, email = ?, guest_no = ?, phone = null "
                       f"where line_id in ({_marks(ids)})", [code, code, code, *ids])
            else:
                wh.run(f"delete from {table} where line_id in ({_marks(ids)})", ids)

    # Places outside the nightly load, whether or not the catalog knows the column.
    terms = sorted(person.terms(), key=len, reverse=True)
    for column in everywhere:
        table, name = column.rsplit(".", 1)
        if table.split(".")[0] not in ("service", "reporting") or not terms:
            continue
        pattern = "|".join(re.escape(t) for t in terms)
        with_ = code if choice == "code" and code else "[removed]"
        wh.run(f"update {table} set {name} = nullif(regexp_replace({name}, ?, ?, 'gi'), '[removed]') "
               f"where regexp_matches({name}, ?, 'i')", (pattern, with_, pattern))

    keys = [f"guest|{g}" for g in sorted(person.guest_nos)]
    keys += [f"email|{e}" for e in sorted(person.emails)]
    keys += [f"phone|{p}" for p in sorted(person.phones)]
    keys += [f"person|{person.name.lower()}|{e}" for e in sorted(person.shared_emails)]
    for key in keys:
        wh.run("insert into privacy.deletion_list values (?, sha256(?), ?, ?)",
               (request["no"], f"{wh_module.LIST_KEY}|{key}", world.TODAY, choice))

    wh.rebuild()
    own = sorted(person.terms() | person.shared_emails)

    def in_extract():
        if not own:
            return 0
        clauses = " or ".join(["lower(coalesce(guest_name, '') || ' ' || coalesce(guest_email, '')) like ?"] * len(own))
        shared = " and lower(coalesce(guest_name, '')) = ?" if person.shared_emails else ""
        values = [f"%{t.lower()}%" for t in own] + ([person.name.lower()] if shared else [])
        return wh.rows(f"select count(*) from extract.guest_sales where ({clauses}){shared}", values)[0][0]

    wh.refresh_extract(full=False)
    result.extract_after_incremental = in_extract()
    if "skip_extract" not in faults:
        wh.refresh_extract(full=True)
    result.extract_after_full = in_extract()


def _late_line(wh, person):
    """The next night the ticket shop sends one of the guest's orders again, with the email on it."""
    if not person.lines:
        return
    line = max(person.lines, key=lambda ln: (ln["bought_at"], ln["line_id"]))
    wh.run(f"insert into landing.ticket_shop_file ({', '.join(line)}) values ({_marks(line)})", list(line.values()))


def _done_text(table, result, count):
    choice = result.choice
    rows = f"{count} row{'s' if count != 1 else ''}"
    if table in ("landing.ticket_shop_file", "bronze.bronze_ticket_lines"):
        return {"delete": f"{rows} deleted.",
                "code": f"{rows}: name, email and guest number replaced by a code, phone emptied.",
                "cut": f"{rows} deleted. The paid sales are kept apart with no tie to the guest."}[choice]
    if table.startswith(("silver.", "gold.")):
        return f"Built again from the copy. It had {rows} about the guest."
    if table.startswith("extract."):
        return (f"The nightly incremental refresh only adds rows and left {result.extract_after_incremental}. "
                f"A full refresh replaced the copy. It had {rows} about the guest.")
    if choice == "code":
        return f"{rows}: the guest's details replaced by the code."
    return f"{rows}: the guest's details taken out."


def run(request_no, choice, faults=frozenset()):
    request = world.request(request_no)
    wh = wh_module.Copy()
    result = Result(request=request, choice=choice, wh=wh)
    result.original_file = wh.records("select * from landing.ticket_shop_file order by line_id")
    month = {s["show_id"]: s["show_day"] for s in world.shows()}[world.SHOW_ON_SCREEN].strftime("%Y-%m")
    totals = _totals(wh)
    result.before = {"tickets": totals[world.SHOW_ON_SCREEN], "returning": _returning(wh, month)}
    snapshot = {table: wh.records(f"select * from {table}") for table in
                ("bronze.bronze_ticket_lines", "service.guest_notes", "reporting.show_followups")}

    person = find.identify(wh, request)
    result.status, result.left = person.status, person.left
    known, everywhere = {}, {}
    if person.status in ("done", "person_part"):
        # A name alone in a note, when two guests have it, is nobody's until a person reads it.
        if person.name_is_shared and wh.rows("select 1 from service.guest_notes where contains(note, ?) "
                                             "and not contains(lower(note), ?)",
                                             (person.name, request["email"].lower() or "@")):
            result.status = "person_part"
            result.left.append("A note names a guest by name only, and two guests have that name.")
        known, everywhere = find.two_looks(wh, person)
        result.missing = [{"column": c, "rows": n} for c, n in everywhere.items() if c not in known]
        _delete(wh, result, person, everywhere, faults)
        _late_line(wh, person)
    result.stopped = wh.nightly_load(door="skip_door" not in faults)
    wh.refresh_extract(full=False)

    after = _totals(wh)
    result.after = {"tickets": after[world.SHOW_ON_SCREEN], "returning": _returning(wh, month)}
    result.falls = {show: totals[show] - after[show] for show in totals if totals[show] != after[show]}
    for table, rows in snapshot.items():
        key = "line_id" if "line_id" in rows[0] else next(iter(rows[0]))
        now = {r[key]: r for r in wh.records(f"select * from {table}")}
        result.changed |= {r[key] for r in rows if now.get(r[key]) != r}
    result.locked = wh.records("select * from privacy.locked_open_refunds")

    if result.status in ("done", "person_part"):
        looked = second_look.look(wh_module.base_path(), wh.con, request)
        for table, label in PLACES:
            held = max((n for c, n in everywhere.items() if c.rsplit(".", 1)[0] == table), default=0)
            still = looked.get(table)
            if not held and not still:
                continue
            second = (f"still found in {still['rows']} {'row' if still['rows'] == 1 else 'rows'}, by {', '.join(still['by'])}" if still
                      else "nothing found")
            result.places.append({"table": table, "label": label, "rows": held, "second": second,
                                  "found": bool(still), "done": _done_text(table, result, held),
                                  "missing": any(m["column"].rsplit(".", 1)[0] == table for m in result.missing)})
        result.found_places = sorted(looked)
    result.sql = list(wh.log)
    return result


def definition():
    return catalog.definition()


def iso(value):
    return value.isoformat() if isinstance(value, date) else value

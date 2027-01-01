"""Forty prepared changes to a night's files, 20 to settle the checks on and 20 to count.

Written before the code that traces and checks. Each takes the files and returns new ones.
"""

from .data import cents, dollars, read_csv, write_csv


def _edit(name, fn):
    def change(files):
        header, rows = read_csv(files[name])
        header, rows = fn(header, [dict(r) for r in rows])
        return {**files, name: write_csv(header, rows)}

    return change


def _values(name, column, fn, every=1, start=0):
    def edit(header, rows):
        for row in rows[start::every]:
            row[column] = fn(row[column], row)
        return header, rows

    return _edit(name, edit)


def _rename(name, old, new):
    def edit(header, rows):
        for row in rows:
            row[new] = row.pop(old)
        return [new if c == old else c for c in header], rows

    return _edit(name, edit)


def _twice(name, n):
    return _edit(name, lambda h, rows: (h, rows + rows[3:3 + n]))


def _drop(name, n):
    return _edit(name, lambda h, rows: (h, rows[:2] + rows[2 + n:]))


def _add_column(name, column):
    return _edit(name, lambda h, rows: ([*h, column], [{**r, column: "x"} for r in rows]))


def _reorder(name):
    return _edit(name, lambda h, rows: (h[::-1], rows))


def _in_cents(value, _row):
    return str(cents(value))


def _negative(value, _row):
    return dollars(-cents(value))


def _swap_states(header, rows):
    late = next(r for r in rows if r["days_unpaid"] != "0" and cents(r["amount_due"]))
    fine = next(r for r in rows if r["days_unpaid"] == "0" and r["status"] == "active"
                and not cents(r["amount_due"]))
    for column in ("days_unpaid", "amount_due"):
        late[column], fine[column] = fine[column], late[column]
    return header, rows


def _swap_payers(header, rows):
    first, second = rows[0], next(r for r in rows if r["amount"] != rows[0]["amount"])
    first["loan_id"], second["loan_id"] = second["loan_id"], first["loan_id"]
    return header, rows


def _to_tomorrow(value, _row):
    return value[:-2] + f"{int(value[-2:]) + 1:02d}"


def _interest_with_fee(value, row):
    return dollars(cents(value) + cents(row["late_fee"]))


def _without_fee(column):
    def fn(value, row):
        amount = cents(value)
        return dollars(amount - 4000 if row.get("days_unpaid", "0") != "0" and amount else amount)

    return _values("loans", column, fn)


# (words for the page, change)
DEV = [
    ("the paid amount is renamed", _rename("payments", "amount", "paid_amount")),
    ("the paid amount comes in cents", _values("payments", "amount", _in_cents)),
    ("the late fee comes with its sign turned", _values("payments", "late_fee", _negative)),
    ("a time zone moves evening payments to the next day", _drop("payments", 14)),
    ("five payments are sent twice", _twice("payments", 5)),
    ("thirty loans are missing", _drop("loans", 30)),
    ("one bank deposit is missing", _drop("deposits", 1)),
    ("loans get a new status word", _values("loans", "status", lambda v, r: "hardship" if v == "active" else v, 9)),
    ("loan numbers in payments lose their leading zeros",
     _values("payments", "loan_id", lambda v, r: v.lstrip("0"))),
    ("some amounts due are empty", _values("loans", "amount_due", lambda v, r: "", 11)),
    ("the amount due now leaves the late fee out", _without_fee("amount_due")),
    ("days unpaid now counts working days only",
     _values("loans", "days_unpaid", lambda v, r: str(int(v) * 5 // 7))),
    ("interest now includes the late fee", _values("payments", "interest", _interest_with_fee)),
    ("payments get a column nobody reads", _add_column("payments", "channel")),
    ("payment columns come in another order", _reorder("payments")),
    ("loan rows come in another order", _edit("loans", lambda h, rows: (h, rows[::-1]))),
    ("two payments swap their loan numbers", _edit("payments", _swap_payers)),
    ("amounts come with a currency sign", _values("payments", "amount", lambda v, r: "$" + v)),
    ("payments are dated tomorrow", _values("payments", "posted_on", _to_tomorrow)),
    ("money owed before is filled with today's balance",
     _values("loans", "owed_before", lambda v, r: r["principal_owed"])),
]

HELD_OUT = [
    ("days unpaid is renamed", _rename("loans", "days_unpaid", "days_late")),
    ("money still owed comes in cents", _values("loans", "principal_owed", _in_cents)),
    ("the paid amount comes with its sign turned", _values("payments", "amount", _negative)),
    ("a time zone moves evening deposits to the next day", _drop("deposits", 2)),
    ("applications are sent twice", _twice("applications", 12)),
    ("eight payments are missing", _drop("payments", 8)),
    ("applications are missing", _drop("applications", 15)),
    ("applications get a new status word",
     _values("applications", "status", lambda v, r: "in review" if v == "waiting" else v, 3)),
    ("loan numbers in loans lose their leading zeros", _values("loans", "loan_id", lambda v, r: v.lstrip("0"))),
    ("some interest values are empty", _values("payments", "interest", lambda v, r: "", 7)),
    ("the paid amount now leaves the late fee out",
     _values("payments", "amount", lambda v, r: dollars(cents(v) - cents(r["late_fee"])))),
    ("money still owed now includes a month of interest",
     _values("loans", "principal_owed", lambda v, r: dollars(cents(v) * 101 // 100))),
    ("an empty missing paper is now the word none",
     _values("applications", "paper_missing", lambda v, r: v or "none")),
    ("loans get a column nobody reads", _add_column("loans", "branch")),
    ("applications get a column nobody reads", _add_column("applications", "source")),
    ("loan columns come in another order", _reorder("loans")),
    ("two loans swap their states", _edit("loans", _swap_states)),
    ("the amount due comes in cents", _values("loans", "amount_due", _in_cents)),
    ("the amount paid out today is rounded down to hundreds",
     _values("loans", "paid_out_today", lambda v, r: dollars(cents(v) // 10000 * 10000))),
    ("the bank list comes in cents", _values("deposits", "amount", _in_cents)),
]

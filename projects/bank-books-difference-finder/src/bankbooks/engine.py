"""Loads the files, runs the six SQL steps in order, and keeps one result per run."""

import calendar
import csv
import hashlib
import io
import json
import re
import sqlite3
import time
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"
SQL = HERE / "sql"
MONTHS = ("2026-12", "2026-11")
RULES = {
    1: "amount and day are the same",
    2: "the amount is the same and the days are at most 5 apart",
    3: "the check number is the same; without a number, rule 2",
    4: "rule 3, and a day's card sales may add up to one line at the bank",
}
PASSES = {1: ["amount"], 2: ["amount"], 3: ["number", "amount"], 4: ["number", "card", "amount"]}
STEP_NAMES = ("Read the bank's file", "Check it", "Read the books", "Pair", "Find the cause", "Tie out")


def settings(repaired):
    """The order of day and month per bank account, and the day from which it holds."""
    rows = [("main", "MDY", "2000-01-01"), ("savings", "MDY", "2000-01-01")]
    if repaired:
        rows.append(("main", "DMY", "2026-12-01"))
    return rows


def _script(name):
    return (SQL / name).read_text()


def _statements(text):
    plain = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("--"))
    return [part.strip() for part in plain.split(";") if part.strip()]


def _execute(db, text, params):
    for statement in _statements(text):
        db.execute(statement, params)


def _params(month, **more):
    year, number = map(int, month.split("-"))
    last = calendar.monthrange(year, number)[1]
    return {"first_day": f"{month}-01", "last_day": f"{month}-{last}", **more}


def _database(bank_text, books_text, setting_rows):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE raw_bank (line_no INTEGER, type, date_text, description, check_no, amount_text)")
    db.execute("CREATE TABLE raw_books (entry_id, date, kind, check_no, party, amount_text)")
    db.execute("CREATE TABLE bank_format (account TEXT, day_month TEXT, holds_from TEXT)")
    line_no = 0
    for row in csv.DictReader(io.StringIO(bank_text)):
        line_no += row["type"] == "LINE"
        db.execute("INSERT INTO raw_bank VALUES (?, ?, ?, ?, ?, ?)",
                   (line_no if row["type"] == "LINE" else 0, row["type"], row["date"], row["description"],
                    row["check_no"], row["amount"]))
    db.executemany("INSERT INTO raw_books VALUES (:entry_id, :date, :kind, :check_no, :party, :amount)",
                   list(csv.DictReader(io.StringIO(books_text))))
    db.executemany("INSERT INTO bank_format VALUES (?, ?, ?)", setting_rows)
    return db


def _one(db, query, params=()):
    return db.execute(query, params).fetchone()


def _step(steps, number, started, rows_in, rows_out, sql, **more):
    steps.append({"name": STEP_NAMES[number], "rows_in": rows_in, "rows_out": rows_out,
                  "ms": round((time.perf_counter() - started) * 1000, 1), "sql": sql, **more})


def _read_and_check(db, account, month, steps):
    params = _params(month, account=account)
    started = time.perf_counter()
    sql = _script("1_read_bank.sql")
    _execute(db, sql, params)
    raw = _one(db, "SELECT count(*), total(CAST(REPLACE(amount_text, '.', '') AS INTEGER)) FROM raw_bank")
    read = _one(db, "SELECT count(*), total(amount) FROM bank_line")
    _step(steps, 0, started, raw[0], read[0], sql, sum_in=int(raw[1]), sum_out=int(read[1]))

    started = time.perf_counter()
    sql = _script("2_check_bank.sql")
    _execute(db, sql, params)
    check = dict(_one(db, "SELECT * FROM file_check"))
    check["balance_gap"] = int(check["balance_gap"])
    check["passed"] = check["bad_dates"] == 0 and check["balance_gap"] == 0
    first, second = check["max_first"] or 0, check["max_second"] or 0
    if first > 12 and second <= 12:
        check["reading"] = "day_first"
    elif second > 12 and first <= 12:
        check["reading"] = "month_first"
    else:
        check["reading"] = "ask" if first <= 12 and second <= 12 else "neither"
    check["examples"] = [dict(row) for row in db.execute("SELECT * FROM bad_line ORDER BY line_no")]
    good = check["lines"] - check["no_date"] - check["other_month"]
    _step(steps, 1, started, check["lines"], good, sql)
    return check


def check_file(bank_text, account, setting_rows, month):
    """Steps 1 and 2 alone, for any account."""
    db = _database(bank_text, "entry_id,date,kind,check_no,party,amount\n", setting_rows)
    return _read_and_check(db, account, month, [])


def _pair(db, rule):
    text = _script("4_pair.sql")
    parts = re.split(r"^-- @(\w+)\n", text, flags=re.MULTILINE)
    section = dict(zip(parts[1::2], parts[2::2]))
    _execute(db, section["setup"], {})
    params = {"numbers": int(rule >= 3), "tolerance": 0 if rule == 1 else 5}
    for name in PASSES[rule]:
        while True:
            for table in ("bank_m", "book_m", "cand"):
                db.execute(f"DELETE FROM {table}")
            _execute(db, section[name], params)
            if not _one(db, "SELECT count(*) FROM cand")[0]:
                break
            before = _settled(db)
            _execute(db, section["round"], {"pass": name})
            if _settled(db) == before:
                _execute(db, section["ties"], {})
    return text


def _settled(db):
    return _one(db, """SELECT (SELECT count(*) FROM pair) + (SELECT count(*) FROM unclear_bank)
                            + (SELECT count(*) FROM unclear_book)""")[0]


def execute(bank_text, books_text, setting_rows, rule, month, account="main"):
    """Run the six steps. A file that fails its check stops the run after step 2."""
    db = _database(bank_text, books_text, setting_rows)
    steps = []
    check = _read_and_check(db, account, month, steps)
    result = {"month": month, "rule": rule, "check": check, "steps": steps}
    if not check["passed"]:
        return {**result, "status": "stopped"}

    params = _params(month, numbers=int(rule >= 3))
    started = time.perf_counter()
    sql = _script("3_read_books.sql")
    _execute(db, sql, params)
    books = _one(db, "SELECT count(*), total(amount) FROM book")
    raw = _one(db, "SELECT count(*) FROM raw_books")[0]
    _step(steps, 2, started, raw, books[0], sql, sum_out=int(books[1]))

    started = time.perf_counter()
    sql = _pair(db, rule)
    sums = _one(db, """
        SELECT (SELECT total(amount) FROM line) + (SELECT total(amount) FROM book),
               (SELECT total(amount) FROM line WHERE id IN (SELECT bank_id FROM pair))
             + (SELECT total(amount) FROM line WHERE id IN (SELECT id FROM unclear_bank))
             + (SELECT total(amount) FROM line WHERE id NOT IN (SELECT bank_id FROM pair)
                  AND id NOT IN (SELECT id FROM unclear_bank))
             + (SELECT total(amount) FROM book WHERE entry_id IN (SELECT entry_id FROM pair))
             + (SELECT total(amount) FROM book WHERE entry_id IN (SELECT id FROM unclear_book))
             + (SELECT total(amount) FROM book WHERE entry_id NOT IN (SELECT entry_id FROM pair)
                  AND entry_id NOT IN (SELECT id FROM unclear_book))""")
    lines_in = _one(db, "SELECT count(*) FROM line")[0]
    paired = _one(db, "SELECT count(*) FROM pair")[0]
    _step(steps, 3, started, lines_in + books[0], paired, sql, sum_in=int(sums[0]), sum_out=int(sums[1]))

    started = time.perf_counter()
    sql = _script("5_find_cause.sql")
    _execute(db, sql, params)
    findings = [dict(row) for row in db.execute(
        """SELECT * FROM finding ORDER BY
             instr('not_cashed,not_entered,wrong_amount,choose,cards_open,not_paired,not_explained', cause),
             day, check_no, bank_amount, book_amount, party""")]
    open_count = _one(db, """SELECT (SELECT count(*) FROM line WHERE id NOT IN (SELECT bank_id FROM pair))
                                  + (SELECT count(*) FROM book WHERE entry_id NOT IN (SELECT entry_id FROM pair))""")[0]
    _step(steps, 4, started, open_count, len(findings), sql)

    started = time.perf_counter()
    sql = _script("6_tie_out.sql")
    _execute(db, sql, params)
    tie = dict(_one(db, "SELECT * FROM tie"))
    _step(steps, 5, started, len(findings), 1, sql)

    pairs = [dict(row) for row in db.execute(
        """SELECT p.bank_id AS bank_line, p.entry_id, p.pass, k.party, k.check_no FROM pair p JOIN book k USING (entry_id)
           ORDER BY p.bank_id, p.entry_id""")]
    lines = [_sentence(finding) for finding in findings]
    return {
        **result,
        "status": "done",
        "pairs": pairs,
        "unclear_entries": [row[0] for row in db.execute("SELECT id FROM unclear_book ORDER BY id")],
        "lines": lines,
        "tie": tie,
        "difference": tie["bank"] - tie["books"],
        "unexplained": tie["unexplained"],
        "counts": {"bank_lines": lines_in, "entries": books[0]},
        "result_file": "".join(f"pair,{p['bank_line']},{p['entry_id']}\n" for p in pairs)
        + "".join(f"finding,{line['cause']},{line['effect']},{line['text']}\n" for line in lines),
    }


def dollars(cents):
    return f"{'-' if cents < 0 else ''}${abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def day_name(iso):
    return f"{calendar.month_name[int(iso[5:7])]} {int(iso[8:10])}"


def _swapped(a, b):
    """The same digits in another order differ by a multiple of 9."""
    return sorted(str(abs(a))) == sorted(str(abs(b))) and (a - b) % 9 == 0


def _sentence(f):
    cause, number = f["cause"], f["check_no"] or ""
    bank, book = f["bank_amount"], f["book_amount"]
    if cause == "not_cashed":
        text = (f"Check {number} to {f['party']}, {dollars(abs(book))}: written {day_name(f['day'])}, "
                "not cashed yet.")
        todo = "Nothing to correct."
    elif cause == "not_entered":
        name = f["party"].capitalize()
        text = f"{name} of {dollars(abs(bank))} on {day_name(f['day'])}: not in the books yet."
        todo = "Enter it."
    elif cause == "wrong_amount":
        text = (f"Check {number} to {f['party']}: cashed for {dollars(abs(bank))}, "
                f"entered as {dollars(abs(book))}.")
        todo = "Two digits are swapped. Correct the entry." if _swapped(bank, book) else "Correct the entry."
    elif cause == "choose":
        each = abs(f["unit_amount"])
        text = (f"{dollars(each)} to {f['party']}: {_count(abs(bank) // each, 'line')} at the bank, "
                f"{_count(f['items'], 'entry', 'entries')} that could be meant.")
        todo = "A person has to choose. The total is the same either way."
    elif cause == "cards_open":
        lines = f["unit_amount"]
        text = (f"Card sales not added up: {_count(f['items'] - lines, 'sale')} in the books ({dollars(book)}) "
                f"and {_count(lines, 'line')} at the bank ({dollars(bank)}).")
        if not f["effect"]:
            text += " They do not change the difference."
        todo = "Rule 4 adds up a day's sales."
    elif cause == "not_paired":
        text = (f"{_count(f['items'], 'payment')} {'is' if f['items'] == 1 else 'are'} at the bank and in the books, "
                "but this rule did not pair them. They do not change the difference.")
        todo = "Try another rule."
    else:
        where = "at the bank" if bank is not None else "in the books"
        what = f"Check {number}" if number else f["party"]
        text = f"Not explained: {what}, {dollars(abs(bank if bank is not None else book))}, {where} only."
        todo = "A person has to look at it."
    return {"cause": cause, "check_no": number, "effect": f["effect"], "text": text, "todo": todo}


def _count(n, one, many=None):
    return f"{n} {one if n == 1 else many or one + 's'}"


def truth_counts(result, month):
    """Hold the pairing against the answer key the made-up data was written with."""
    folder = DATA / month
    truth = {int(r["entry_id"]): int(r["bank_line"]) if r["bank_line"] else None
             for r in csv.DictReader((folder / "truth.csv").open())}
    rows = [r for r in csv.DictReader((folder / "bank.csv").open()) if r["type"] == "LINE"]
    alike = {i: (r["date"], r["amount"], r["check_no"], r["description"]) for i, r in enumerate(rows, 1)}
    paired = {p["entry_id"]: p["bank_line"] for p in result["pairs"]}
    unsure = set(result["unclear_entries"])
    found = {"left_open": [], "wrong": [], "unclear": [], "right": []}
    for entry, true_line in truth.items():
        line = paired.get(entry)
        if line is None:
            if entry in unsure:
                found["unclear"].append(entry)
            elif true_line is not None:
                found["left_open"].append(entry)
            else:
                found["right"].append(entry)
        elif line == true_line:
            found["right"].append(entry)
        elif true_line is not None and alike[line] == alike[true_line]:
            found["unclear"].append(entry)
        else:
            found["wrong"].append(entry)
    return found


def entry_names(month):
    rows = csv.DictReader((DATA / month / "books.csv").open())
    return {int(r["entry_id"]): (f"check {r['check_no']}" if r["check_no"] else r["party"])
            + f", {dollars(abs(int(r['amount'].replace('.', ''))))}" for r in rows}


def run(month, repaired, rule, store=None):
    """One press of the button, on the files of one month."""
    bank_text = (DATA / month / "bank.csv").read_text()
    books_text = (DATA / month / "books.csv").read_text()
    rows = settings(repaired)
    result = execute(bank_text, books_text, rows, rule, month)
    if result["status"] == "done":
        found = truth_counts(result, month)
        result["found"] = found
        result["counts"].update({key: len(found[key]) for key in ("left_open", "wrong", "unclear")})
        if store:
            mark = hashlib.sha256(json.dumps([bank_text, books_text, rows, rule]).encode()).hexdigest()
            save(store, mark, result["result_file"].splitlines())
    return result


def save(path, fingerprint, lines):
    """All lines of one run, or none. The same run again adds nothing."""
    db = sqlite3.connect(path, timeout=10)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS run (fingerprint TEXT PRIMARY KEY)")
            db.execute("CREATE TABLE IF NOT EXISTS run_line (fingerprint TEXT, place INTEGER, line TEXT)")
        with db:
            if db.execute("INSERT OR IGNORE INTO run VALUES (?)", (fingerprint,)).rowcount:
                db.executemany("INSERT INTO run_line VALUES (?, ?, ?)",
                               ((fingerprint, place, line) for place, line in enumerate(lines)))
    finally:
        db.close()

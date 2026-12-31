"""Runs AI-written SQL on made-up data and compares it with a known-good answer before it may ship."""
import re
import sqlite3

SCHEMA = """
CREATE TABLE guests(guest_id INTEGER PRIMARY KEY, market TEXT, email TEXT, marketing_consent INTEGER);
CREATE TABLE bookings(booking_id INTEGER PRIMARY KEY, guest_id INTEGER, market TEXT, status TEXT, fare_usd INTEGER);
CREATE TABLE payments(payment_id INTEGER PRIMARY KEY, booking_id INTEGER, amount_usd INTEGER);
"""
MARKETS = ("US", "CA", "GB", "DE")

TASKS = {
    "revenue": {
        "title": "Booked revenue by market, confirmed bookings only",
        "reference": "SELECT market, SUM(fare_usd) AS revenue_usd FROM bookings WHERE status='confirmed' GROUP BY market",
        "ai": "SELECT b.market, SUM(b.fare_usd) AS revenue_usd\nFROM bookings b\nJOIN payments p ON p.booking_id = b.booking_id\n"
              "WHERE b.status = 'confirmed'\nGROUP BY b.market",
        "fixed": "SELECT market, SUM(fare_usd) AS revenue_usd\nFROM bookings\nWHERE status = 'confirmed'\nGROUP BY market",
    },
    "offer": {
        "title": "Guests who may be emailed about a spring offer",
        "reference": "SELECT guest_id, email FROM guests WHERE marketing_consent=1",
        "ai": "SELECT *\nFROM guests\nWHERE market IN ('US', 'CA', 'GB', 'DE')",
        "fixed": "SELECT guest_id, email\nFROM guests\nWHERE marketing_consent = 1",
    },
}


def database():
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    for i in range(1, 241):
        market = MARKETS[i % 4]
        db.execute("INSERT INTO guests VALUES(?,?,?,?)", (i, market, f"guest{i}@example.com", 0 if i % 5 == 0 else 1))
    pid = 0
    for i in range(1, 601):
        guest = (i * 7) % 240 + 1
        fare = 1800 + (i * 137) % 4200
        status = "cancelled" if i % 9 == 0 else "confirmed"
        db.execute("INSERT INTO bookings VALUES(?,?,?,?,?)", (i, guest, MARKETS[guest % 4], status, fare))
        for part in (1, 2) if i % 3 == 0 else (1,):
            pid += 1
            db.execute("INSERT INTO payments VALUES(?,?,?)", (pid, i, fare // 2 if i % 3 == 0 else fare))
    db.commit()
    return db


def _guard(action, *_):
    allowed = (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION)
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def run(sql):
    db = database()
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100_000)
    db.set_authorizer(_guard)
    steps = [0]

    def tick():
        steps[0] += 1
        return steps[0] > 2000

    db.set_progress_handler(tick, 1000)
    try:
        cursor = db.execute(sql)
        rows = cursor.fetchmany(5001)
        columns = [d[0] for d in cursor.description or []]
    finally:
        db.close()
    return columns, rows


class BadQuery(ValueError):
    pass


def standard(sql):
    """The team standard, checked on the text with comments and string contents removed."""
    text = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.DOTALL)
    text = re.sub(r"'[^']*'", "''", text).lower()
    found = []
    if re.search(r"\bselect\s+(distinct\s+)?(\w+\.)?\*", text):
        found.append({"rule": "select-star", "why": "SELECT * reads every column, costs more and leaks new columns."})
    if re.search(r"\b(email|guests)\b", text) and not re.search(r"\bmarketing_consent\s*(=\s*1\b|is\s+true\b)", text):
        found.append({"rule": "consent", "why": "Reads guest contact data without filtering on marketing_consent."})
    if re.search(r"\bjoin\s+payments\b", text) and re.search(r"\bsum\s*\(\s*(\w+\.)?fare_usd\b", text):
        found.append({"rule": "fan-out", "why": "Sums a booking fare after joining payments: a booking paid twice counts twice."})
    if re.search(r"\bfrom\s+\w+(\s+(as\s+)?\w+)?\s*,\s*\w+", text) or re.search(r"\bcross\s+join\b", text):
        found.append({"rule": "cartesian", "why": "Comma or cross join multiplies rows and cost."})
    return found


def check(task, sql):
    if task not in TASKS:
        raise BadQuery("unknown task")
    if not sql.strip():
        raise BadQuery("paste one SELECT statement")
    try:
        columns, rows = run(sql)
    except (sqlite3.Error, sqlite3.Warning) as error:
        raise BadQuery(f"the query did not run: {error}") from None
    expected_columns, expected = run(TASKS[task]["reference"])
    same = len(columns) == len(expected_columns) and sorted(map(repr, rows)) == sorted(map(repr, expected))
    findings = standard(sql)
    total = None
    if task == "revenue" and len(columns) == 2 and all(isinstance(r[1], (int, float)) for r in rows):
        total = {"got_usd": sum(r[1] for r in rows), "expected_usd": sum(r[1] for r in expected)}
    return {"verdict": "PASS" if same and not findings else "BLOCK", "answer_matches": same, "rows": len(rows),
            "expected_rows": len(expected), "columns": columns, "sample": [list(map(str, r)) for r in rows[:5]],
            "total": total, "findings": findings}

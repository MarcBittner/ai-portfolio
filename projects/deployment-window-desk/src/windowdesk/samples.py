"""Tonight's sample papers, and the customer's database the scripts really run against."""
import sqlite3
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent / "sample"
RELEASE, BEFORE = "24.6.2", "24.6.1"
DUPLICATE, DUPLICATE_ROWS = "TW-204117", (118, 290)


def sample() -> dict:
    read = {k: (HERE / f).read_text() for k, f in (("variables", "variables.json"), ("report", "report.xml"),
                                                   ("script", "deploy.sql"), ("runonce", "runonce.sql"))}
    return {
        "ticket": {"number": "CHG0048213", "approval": "Approved", "customer": "Tidewell Home Loans",
                   "environment": "Production", "database": "Tidewell_Prod", "release": RELEASE,
                   "start": "21:00", "end": "23:00"},
        **read, "signoffs": [], "trouble": "duplicates", "actions": [],
        "times": {"restore": 35, "recheck": 10, "DBA": 20, "Dev Support": 30, "Networking": 15, "EA": 30}}


def build(path: Path, duplicate: bool) -> None:
    db = sqlite3.connect(path)
    db.executescript("""
        PRAGMA synchronous=OFF;
        CREATE TABLE Loan (LoanId INT NOT NULL PRIMARY KEY, LoanNumber NVARCHAR(20) NOT NULL, Borrower NVARCHAR(80),
            Status NVARCHAR(20) NOT NULL, Rate DECIMAL(6,3), FaxNumber NVARCHAR(20), BrokerNote NVARCHAR(500));
        CREATE TABLE RateLock (RateLockId INT NOT NULL PRIMARY KEY, LoanId INT NOT NULL, ExpiresOn DATE NOT NULL,
            Status NVARCHAR(20) NOT NULL);
        CREATE TABLE ReleaseHistory (Version NVARCHAR(20) NOT NULL, AppliedOn DATETIME);
        CREATE TABLE RunOnceHistory (ScriptId INT NOT NULL PRIMARY KEY, AppliedOn DATETIME);""")
    db.execute("BEGIN")
    for i in range(1, 401):
        number = DUPLICATE if duplicate and i in DUPLICATE_ROWS else f"TW-{204000 + i - 1}"
        if i == DUPLICATE_ROWS[0]:
            number = DUPLICATE
        db.execute("INSERT INTO Loan VALUES (?,?,?,?,?,NULL,?)",
                   (i, number, f"Borrower {i:03}", ("In process", "Locked", "Closed")[i % 3], 5.5 + i % 12 / 8,
                    "Call before noon" if i % 33 == 0 else None))
    for i in range(1, 151):
        ends = date(2026, 5, 20) + timedelta(days=i % 60)
        db.execute("INSERT INTO RateLock VALUES (?,?,?,'Active')", (i, i * 2, ends.isoformat()))
    db.execute("INSERT INTO ReleaseHistory VALUES (?, '2026-05-16 21:41')", (BEFORE,))
    db.execute("INSERT INTO RunOnceHistory VALUES (146, '2026-05-16 21:20')")
    db.commit()
    db.close()

"""The seven exports: their columns, how a row is checked, and how they become one SQLite database."""

import csv
import io
import re
import sqlite3
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import lru_cache

from pydantic import BaseModel, Field, field_validator

FORMAT = "%Y-%m-%d %H:%M"
MAX_ROWS = 3000

COLUMNS = {
    "accounts": ["account_id", "name"],
    "requests": ["request_id", "submitted_at", "form", "form_version", "account_id", "contact_email", "service",
                 "source_lang", "target_lang", "file_mb", "needed_by", "quote"],
    "deals": ["deal_id", "request_id", "account_id", "created_at", "amount"],
    "payments": ["payment_id", "deal_id", "amount", "status", "paid_at"],
    "projects": ["project_id", "external_ref", "account_id", "service", "source_lang", "target_lang", "created_at",
                 "created_by", "status"],
    "invoices": ["invoice_id", "project_id", "amount", "created_at"],
    "emails": ["email_id", "deal_id", "to_email", "status", "sent_at"],
}
TIMES = {"submitted_at", "needed_by", "created_at", "paid_at", "sent_at"}
MONEY = {"quote", "amount"}
MAY_BE_EMPTY = {"external_ref"}
ALLOWED = {
    ("requests", "service"): ["translation", "interpreting"],
    ("projects", "service"): ["translation", "interpreting"],
    ("payments", "status"): ["succeeded", "failed", "refunded"],
    ("projects", "status"): ["open", "delivered", "cancelled"],
    ("projects", "created_by"): ["sync", "person", "repair"],
    ("emails", "status"): ["delivered", "queued", "bounced", "by phone"],
}
# Two of these rows with the same id would make every join below ambiguous.
KEYS = {t: c[0] for t, c in COLUMNS.items()}

@lru_cache(maxsize=8)
def read_map(text: str) -> dict[str, str]:
    pairs = (line.split("=") for line in text.splitlines() if line.strip())
    return {a.strip().lower(): b.strip().upper() for a, b in pairs}


Tables = dict[str, list[dict[str, str]]]


class BadRows(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


class Settings(BaseModel):
    as_of: str
    project_minutes: int = Field(10, ge=1, le=10080)
    invoice_minutes: int = Field(60, ge=1, le=10080)
    email_minutes: int = Field(15, ge=1, le=10080)
    deal_minutes: int = Field(5, ge=1, le=10080)
    language_map: str = Field("", max_length=5000)

    @field_validator("as_of")
    @classmethod
    def _time(cls, v: str) -> str:
        return clean_time(v)

    @field_validator("language_map")
    @classmethod
    def _map(cls, v: str) -> str:
        for n, line in enumerate(v.splitlines(), 1):
            if line.strip() and not re.fullmatch(r"\s*[\w-]+\s*=\s*[\w-]+\s*", line):
                raise ValueError(f"language map, line {n}: write it like es-419=ES-LA")
        return v

    def to_system(self, code: str) -> str | None:
        """The project system's name for a form language, or None where nobody has decided it yet."""
        known = read_map(self.language_map).get(code.lower())
        if known:
            return known
        return code.upper() if re.fullmatch(r"[A-Za-z]{2,3}", code) else None

    def before(self, minutes: int) -> str:
        return (datetime.strptime(self.as_of, FORMAT) - timedelta(minutes=minutes)).strftime(FORMAT)


def clean_time(value: str) -> str:
    text = value.strip().replace("T", " ")[:16]
    try:
        time = datetime.strptime(text, FORMAT)
        if time.year < 2000:
            raise ValueError
        return time.strftime(FORMAT)
    except ValueError:
        raise ValueError(f"'{value[:40]}' is not a time like 2026-12-07 09:00") from None


def cents(text: str) -> int:
    value = text.strip().replace(",", "").lstrip("$")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise ValueError(f"'{text[:40]}' is not an amount like 120.00") from None
    if not amount.is_finite() or amount < 0 or amount > 10_000_000 or amount * 100 != int(amount * 100):
        raise ValueError(f"'{text[:40]}' is not an amount like 120.00")
    return int(amount * 100)


def money(value: int) -> str:
    return f"{value // 100}.{value % 100:02d}"


def usd(value: int) -> str:
    """For sentences; money() is for cells."""
    return f"{value // 100:,}.{value % 100:02d}"


def clean_cell(table: str, column: str, value: str) -> str:
    value = value.strip()
    if not value:
        if column in MAY_BE_EMPTY:
            return ""
        raise ValueError("is empty")
    if len(value) > 200:
        raise ValueError("is longer than 200 characters")
    if column in TIMES:
        return clean_time(value)
    if column in MONEY:
        return money(cents(value))
    if column == "file_mb" and not re.fullmatch(r"\d{1,6}(\.\d+)?", value):
        raise ValueError(f"'{value[:40]}' is not a size in MB")
    allowed = ALLOWED.get((table, column))
    if allowed:
        value = value.lower()
        if value not in allowed:
            raise ValueError(f"'{value[:40]}' is not one of: {', '.join(allowed)}")
    return value


def clean_rows(table: str, rows: list[dict[str, str]], first_line: int = 1) -> list[dict[str, str]]:
    errors, out, seen = [], [], {}
    if len(rows) > MAX_ROWS:
        raise BadRows([f"{table}: {len(rows)} rows, the limit is {MAX_ROWS}"])
    for n, row in enumerate(rows, first_line):
        clean = {}
        for column in COLUMNS[table]:
            try:
                clean[column] = clean_cell(table, column, str(row.get(column) or ""))
            except ValueError as e:
                errors.append(f"{table}, line {n}, {column}: {e}")
        key = clean.get(KEYS[table])
        if key and key in seen:
            errors.append(f"{table}, line {n}: {key} is already on line {seen[key]}")
        elif key:
            seen[key] = n
        out.append(clean)
    if errors:
        raise BadRows(errors[:8] + ([f"and {len(errors) - 8} more"] if len(errors) > 8 else []))
    return out


def clean_tables(tables: Tables) -> Tables:
    unknown = set(tables) - set(COLUMNS)
    if unknown:
        raise BadRows([f"unknown table: {min(unknown)[:40]}"])
    return {t: clean_rows(t, tables.get(t, [])) for t in COLUMNS}


def parse_csv(table: str, text: str) -> list[dict[str, str]]:
    if table not in COLUMNS:
        raise BadRows([f"unknown table: {table[:40]}"])
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()))
    try:
        header = [h.strip().lower() for h in reader.fieldnames or []]
        missing = [c for c in COLUMNS[table] if c not in header]
        if missing:
            raise BadRows([f"{table}: the first line must name the columns. Missing: {', '.join(missing)}"])
        reader.fieldnames = header
        rows = list(reader)
    except csv.Error as e:
        raise BadRows([f"{table}: this is not readable as CSV ({e})"]) from None
    return clean_rows(table, rows, first_line=2)


def load(tables: Tables) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    for table, columns in COLUMNS.items():
        kinds = [f"{c} {'INTEGER' if c in MONEY else 'TEXT'} NOT NULL" for c in columns]
        kinds[0] += " PRIMARY KEY"
        db.execute(f"CREATE TABLE {table} ({', '.join(kinds)})")
        db.executemany(
            f"INSERT INTO {table} VALUES ({', '.join('?' * len(columns))})",
            [[cents(r[c]) if c in MONEY else r[c] for c in columns] for r in tables[table]],
        )
    db.executescript("""
        CREATE INDEX deal_request ON deals(request_id);
        CREATE INDEX payment_deal ON payments(deal_id);
        CREATE INDEX project_ref ON projects(external_ref);
        CREATE INDEX project_account ON projects(account_id, external_ref, service, created_at, project_id);
        CREATE INDEX invoice_project ON invoices(project_id);
        CREATE INDEX email_deal ON emails(deal_id);
    """)
    return db


def dump(db: sqlite3.Connection) -> Tables:
    return {
        t: [{c: money(r[c]) if c in MONEY else r[c] for c in columns}
            for r in db.execute(f"SELECT * FROM {t} ORDER BY rowid")]
        for t, columns in COLUMNS.items()
    }

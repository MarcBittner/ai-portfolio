"""Ledger lines for two months, the change per account, and what the lines themselves prove."""
import csv
import hashlib
import io
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date

MAX_LINES = 20_000
COLUMNS = ["id", "date", "account", "counterparty", "source", "ref", "memo", "amount"]


@dataclass(frozen=True)
class Line:
    id: str
    date: str
    account: str
    counterparty: str
    source: str  # BILL, ACCRUAL, REVERSAL, PAYROLL, CARD, JOURNAL or CORRECTION
    ref: str
    memo: str
    cents: int

    @property
    def month(self):
        return self.date[:7]


def cents(text, line=None):
    clean = str(text).strip().replace("$", "").replace(",", "")
    if clean.startswith("(") and clean.endswith(")"):
        clean = "-" + clean[1:-1]
    if not re.fullmatch(r"-?\d{1,12}(\.\d{1,2})?", clean):
        where = f"Line {line}: amount" if line else "Amount"
        raise ValueError(f"{where} \"{str(text)[:30]}\" is not a number like 1250.00.")
    whole, _, part = clean.lstrip("-").partition(".")
    value = int(whole) * 100 + int(part.ljust(2, "0") or 0)
    return -value if clean.startswith("-") else value


def money(c):
    text = f"${abs(c) / 100:,.2f}".removesuffix(".00")
    return f"-{text}" if c < 0 else text


def parse(text):
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    lines, seen = [], set()
    try:
        head = [h.strip().lower() for h in next(reader, [])]
        missing = [c for c in COLUMNS if c not in head]
        if missing:
            raise ValueError(f"The first line must name the columns. Missing: {', '.join(missing)}.")
        for row in reader:
            n = reader.line_num
            if not any(c.strip() for c in row):
                continue
            if len(row) != len(head):
                raise ValueError(f"Line {n}: {len(row)} values, but the first line names {len(head)} columns.")
            r = {h: v.strip() for h, v in zip(head, row, strict=True)}
            try:
                date.fromisoformat(r["date"])
            except ValueError:
                raise ValueError(f"Line {n}: date is \"{r['date'][:30]}\". Write dates as 2026-11-30.") from None
            if not r["id"] or r["id"] in seen:
                raise ValueError(f"Line {n}: every line needs an id of its own; \"{r['id'][:30]}\" is not one.")
            if not r["account"]:
                raise ValueError(f"Line {n}: the account is empty.")
            seen.add(r["id"])
            lines.append(Line(r["id"], r["date"], r["account"], r["counterparty"] or "(none)", r["source"].upper(),
                              r["ref"], r["memo"], cents(r["amount"], n)))
            if len(lines) > MAX_LINES:
                raise ValueError(f"The file has more than {MAX_LINES:,} lines. Send two months only.")
    except csv.Error as e:
        raise ValueError(f"Line {reader.line_num}: this is not readable as CSV ({e}).") from None
    if len({x.month for x in lines}) < 2:
        raise ValueError("The file must hold lines from two months, so that there is a change to explain.")
    return lines


def as_csv(lines):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS)
    for x in lines:
        w.writerow([x.id, x.date, x.account, x.counterparty, x.source, x.ref, x.memo, f"{x.cents / 100:.2f}"])
    return out.getvalue()


class Books:
    """The two latest months of a ledger."""

    def __init__(self, lines):
        months = sorted({x.month for x in lines})
        self.prior, self.current = months[-2:]
        self.lines = [x for x in lines if x.month in (self.prior, self.current)]
        self.by_id = {x.id: x for x in self.lines}
        self.accounts = defaultdict(list)
        for x in self.lines:
            self.accounts[x.account].append(x)

    def total(self, lines, month):
        return sum(x.cents for x in lines if x.month == month)

    def change(self, lines):
        return self.total(lines, self.current) - self.total(lines, self.prior)

    def parties(self, account):
        out = defaultdict(list)
        for x in self.accounts[account]:
            out[x.counterparty].append(x)
        return out

    def stamp(self, account):
        """Fingerprint of the account's lines: a signature given to one set of lines is void for another."""
        rows = sorted(repr(sorted(asdict(x).items())) for x in self.accounts[account])
        return hashlib.sha256("\n".join(rows).encode()).hexdigest()[:16]

    # What the lines prove. Each test returns the lines that prove it, or [].

    def duplicate(self, lines):
        """The same bill number and amount twice this month, less any that were already reversed."""
        groups = defaultdict(list)
        for x in lines:
            if x.month == self.current and x.ref:
                groups[(x.counterparty, x.ref, abs(x.cents))].append(x)
        for rows in groups.values():
            plus = [x for x in rows if x.cents > 0]
            if len(plus) - sum(x.cents < 0 for x in rows) >= 2:
                return plus
        return []

    def unreversed(self, lines):
        """Last month's accrual still stands although this month holds the bill for it."""
        for a in lines:
            if a.source != "ACCRUAL" or a.month != self.prior or a.cents <= 0:
                continue
            mine = [x for x in lines if x.month == self.current and x.counterparty == a.counterparty]
            gone = any(x.cents == -a.cents and x.source in ("REVERSAL", "CORRECTION") for x in mine)
            bill = next((x for x in mine if x.source == "BILL" and x.cents == a.cents and x.ref == a.ref), None)
            if bill and not gone:
                return [a, bill]
        return []

    def moved(self, account, party):
        """The same counterparty and amount left one account and turned up in another."""
        mine = [x for x in self.accounts[account] if x.counterparty == party]
        delta = self.change(mine)
        if not delta or (self.total(mine, self.prior) and self.total(mine, self.current)):
            return []
        for other, rows in self.accounts.items():
            if other == account:
                continue
            theirs = [x for x in rows if x.counterparty == party]
            if theirs and self.change(theirs) == -delta and not (
                    self.total(theirs, self.prior) and self.total(theirs, self.current)):
                return mine + theirs
        return []

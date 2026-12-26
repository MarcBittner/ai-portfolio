"""Reading text exactly: separators, numbers in two notations, dates in three orders, money in whole smallest units."""
import csv
import io
import re
from datetime import date
from decimal import Decimal
from functools import lru_cache

MAX_ROWS = 3000
MAX_COLUMNS = 40
EXPONENT = {**{c: 0 for c in ("JPY", "KRW", "ISK", "CLP", "VND", "UGX", "XAF", "XOF", "PYG", "RWF")},
            **{c: 3 for c in ("KWD", "BHD", "JOD", "OMR", "TND", "IQD", "LYD")},
            **{c: 2 for c in ("EUR USD GBP CHF SEK NOK DKK PLN CZK HUF RON BGN UAH MDL GEL AMD TRY RSD ALL MKD BAM AUD CAD NZD "
                              "SGD HKD CNY INR ZAR BRL MXN AED SAR ILS THB MYR IDR PHP EGP MAD KZT AZN").split()}}
_NUMBER = {",": re.compile(r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?"), ".": re.compile(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")}
_DATE = {"ymd": (re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[T ][\d:.+Z-]*)?"), (0, 1, 2)),
         "dmy": (re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})"), (2, 1, 0)),
         "mdy": (re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})"), (2, 0, 1))}


@lru_cache(maxsize=20_000)
def number(text: str, mark: str) -> Decimal | None:
    s = re.sub(r"[\s'’\u00a0\u202f]", "", text)
    sign = 1
    if s.startswith("(") and s.endswith(")"):
        s, sign = s[1:-1], -1
    elif s.endswith("-"):
        s, sign = s[:-1], -1
    elif s[:1] in ("-", "+", "−"):
        s, sign = s[1:], 1 if s[0] == "+" else -1
    if len(s) > 24 or not _NUMBER[mark].fullmatch(s) or not s.isascii():
        return None
    s = s.replace("." if mark == "," else ",", "").replace(",", ".")
    # beyond a trillion, 3,000 rows could overflow the 64-bit sums of the ledger
    return sign * Decimal(s) if Decimal(s) < 10**12 else None


@lru_cache(maxsize=20_000)
def to_minor(value: Decimal | None, unit: str, currency: str) -> int | None:
    """Whole smallest units of the currency, or None when the value has a fraction of one."""
    if value is None or currency not in EXPONENT:
        return None
    e = EXPONENT[currency]
    shift = {"major": e, "hundredth": e - 2, "iso": 0}[unit]
    v = value.scaleb(shift)
    return int(v) if v == v.to_integral_value() else None


def show(minor: int | None, currency: str) -> str | None:
    if minor is None:
        return None
    e = EXPONENT[currency]
    s = str(abs(minor)).rjust(e + 1, "0")
    return ("-" if minor < 0 else "") + (f"{s[:-e]}.{s[-e:]}" if e else s)


@lru_cache(maxsize=5_000)
def day(text: str, order: str) -> str | None:
    pattern, at = _DATE[order]
    m = pattern.fullmatch(text.strip())
    if not m or not text.isascii():
        return None
    y, mo, d = (int(m.groups()[i]) for i in at)
    try:
        return date(y + 2000 if y < 100 else y, mo, d).isoformat()
    except ValueError:
        return None


def table(text: str) -> dict:
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not text.strip():
        raise ValueError("The file is empty.")
    first = text.split("\n", 1)[0]
    sep = max(";\t|,", key=first.count)
    try:
        lines = list(csv.reader(io.StringIO(text, newline=""), delimiter=sep, strict=True))
    except csv.Error as e:
        raise ValueError(f"The file cannot be split into columns: {e}.") from e
    header = [h.strip() for h in lines[0]]
    if len(header) < 2:
        raise ValueError("The first line needs at least two column names, split by ; , | or a tab.")
    if len(header) > MAX_COLUMNS:
        raise ValueError(f"At most {MAX_COLUMNS} columns.")
    if "" in header or max(map(len, header)) > 80:
        raise ValueError("Each column needs a name of at most 80 characters in the first line.")
    twice = next((h for h in header if header.count(h) > 1), None)
    if twice:
        raise ValueError(f"The column {twice} appears twice.")
    rows = []
    for n, r in enumerate(lines[1:], 2):
        if not any(c.strip() for c in r):
            raise ValueError(f"Line {n} is empty.")
        if len(r) != len(header):
            raise ValueError(f"Line {n} has {len(r)} cells, the first line has {len(header)}.")
        rows.append([c.strip() for c in r])
    if not rows:
        raise ValueError("There are no rows under the first line.")
    if len(rows) > MAX_ROWS:
        raise ValueError(f"At most {MAX_ROWS:,} rows at a time.")
    return {"sep": sep, "header": header, "rows": rows}


def advice(text: str) -> dict[tuple[str, str], int]:
    """The client's own totals: date, currency, total."""
    try:
        t = table(text)
    except ValueError as e:
        raise ValueError(f"Payout advice: {e}") from e
    names = [h.lower() for h in t["header"]]
    lacking = [n for n in ("date", "currency", "total") if n not in names]
    if lacking:
        raise ValueError(f"Payout advice: the first line must name date, currency and total. Missing: {', '.join(lacking)}.")
    at = [names.index(n) for n in ("date", "currency", "total")]
    marks = [m for m in ",." if all(number(r[at[2]], m) is not None for r in t["rows"])] or [",", "."]
    out: dict[tuple[str, str], int] = {}
    for n, r in enumerate(t["rows"], 2):
        d, c, total = (r[i] for i in at)
        when, ccy = day(d, "ymd"), c.upper()
        if when is None:
            raise ValueError(f'Payout advice, line {n}: "{d[:20]}" is no date. Use 2026-04-01.')
        if ccy not in EXPONENT:
            raise ValueError(f'Payout advice, line {n}: "{c[:10]}" is no currency this tool knows.')
        minor = next((v for m in marks if (v := to_minor(number(total, m), "major", ccy)) is not None), None)
        if minor is None:
            raise ValueError(f'Payout advice, line {n}: "{total[:20]}" is no amount in {ccy}.')
        if (when, ccy) in out:
            raise ValueError(f"Payout advice, line {n}: {when} {ccy} appears twice.")
        out[when, ccy] = minor
    return out

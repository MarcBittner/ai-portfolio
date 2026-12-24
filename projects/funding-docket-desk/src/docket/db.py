import os
from datetime import date, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .rules import DEFAULTS

SCHEMA = Path(__file__).with_name("schema.sql").read_text()

# id, homeowner, address, city, home value, mortgage balance, investment, funding in days
FILES = [
    ("HF-2041", "Rosa Delgado", "418 Alder Court", "Sacramento, CA", 720000, 352000, 90000, 9),
    ("HF-2042", "Marcus Bell", "77 Harbor Street", "Oakland, CA", 640000, 398000, 95000, 12),
    ("HF-2043", "Priya Raman", "1290 Juniper Way", "Phoenix, AZ", 510000, 300000, 60000, 10),
    ("HF-2044", "Dwayne Porter", "52 Linden Road", "Denver, CO", 580000, 310000, 70000, 15),
    ("HF-2045", "Helen Okafor", "905 Maple Drive", "Tampa, FL", 450000, 270000, 55000, 8),
    ("HF-2046", "Tom Nguyen", "33 Birch Lane", "Portland, OR", 500000, 330000, 60000, 14),
    ("HF-2047", "Grace Lindqvist", "610 Cedar Avenue", "Columbus, OH", 390000, 190000, 45000, 18),
    ("HF-2048", "Ivan Petrov", "24 Aspen Court", "Reno, NV", 610000, 280000, 80000, 16),
]


def long(d: date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def payoff(name: str, address: str, amount: float, good: date) -> str:
    return (f"NORTHFIELD HOME LOANS\nPayoff statement\n\nBorrower: {name}\nProperty address: {address}\n\n"
            f"Total payoff amount: ${amount:,.2f}\nGood through: {long(good)}\nPer diem after that date applies.")


def insurance(name: str, address: str, expires: date) -> str:
    return (f"HEARTHSTONE MUTUAL\nHomeowners policy declarations\n\nNamed insured: {name}\n"
            f"Insured location: {address}\nDwelling coverage: $425,000.00\nPolicy end: {long(expires)}")


def insurance_letter(name: str, address: str, expires: date) -> str:
    return (f"HEARTHSTONE MUTUAL\n\nTo whom it may concern,\nWe are writing about the house at {address}, which "
            f"{name} insures with us. The homeowners cover is paid up and runs until {long(expires)}.")


def tax(name: str, address: str, past_due: float) -> str:
    return (f"COUNTY TREASURER\nProperty tax statement\n\nOwner of record: {name}\nSitus address: {address}\n"
            f"Current installment: $2,940.00\nPast due amount: ${past_due:,.2f}")


def mail(today: date) -> list[tuple[str, str, str]]:
    out = []
    for fid, name, address, _, _, balance, _, days in FILES:
        funding = today + timedelta(days=days)
        good = funding + timedelta(days=-2 if fid == "HF-2042" else 14)
        out.append((fid, "payoff", payoff(name, address, balance - 812.40, good)))
        if fid == "HF-2047":
            continue
        cover = funding + timedelta(days=75 if fid == "HF-2043" else 220)
        if fid == "HF-2045":
            out.append((fid, "insurance", insurance("Helen Okafor", "950 Maple Drive", cover)))
        elif fid == "HF-2048":
            out.append((fid, "insurance", insurance_letter(name, address, cover)))
        else:
            out.append((fid, "insurance", insurance(name, address, cover)))
        out.append((fid, "tax", tax(name, address, 2180.00 if fid == "HF-2044" else 0)))
    out.append(out[0])
    return out


def replacements(today: date) -> list[dict]:
    funding = today + timedelta(days=12)
    return [{"label": "New payoff letter for HF-2042", "file_id": "HF-2042", "kind": "payoff",
             "body": payoff("Marcus Bell", "77 Harbor Street", 397420.15, funding + timedelta(days=20))}]


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset(today: date | None = None) -> None:
    today = today or date.today()
    with connect() as c:
        c.execute(SCHEMA)
        for *row, days in FILES:
            c.execute("INSERT INTO files VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (*row, today + timedelta(days=days)))
        c.execute("INSERT INTO rules (payoff_buffer_days, insurance_days, max_cltv) "
                  "VALUES (%(payoff_buffer_days)s, %(insurance_days)s, %(max_cltv)s)", DEFAULTS)
        for item in mail(today):
            c.execute("INSERT INTO inbox (file_id, kind, body) VALUES (%s,%s,%s)", item)

"""Three fictional vendor exports of the same portfolio, each messy in a different way."""

import csv
import io
import json

PROPS = {"HRB": "Harbor Row", "ELM": "Elm Court", "MKT": "Market Lofts"}

FEED_A = """Property,Unit,Beds,Monthly Rent,Status,As Of
Harbor Row,101,2BR,"$2,450.00",Occupied,12/01/2026
Harbor Row,102,1BR,"$1,980.00",OCC,12/01/2026
Harbor Row,103,Studio,"$1,610.00",Vacant,12/01/2026
Harbor Row,104,2 bed,"$2,500.00",Notice,12/01/2026
Elm Court,A1,3BR,"$3,100.00",Leased,12/01/2026
Elm Court,A2,1BR,n/a,Occupied,12/01/2026
Elm Court,A3,2BR,"$2,275.00",Occupied,13/45/2026
Market Lofts,12,Studio,"$1,745.00",VAC,12/01/2026
"""

FEED_B = [
    {
        "prop_code": "HRB",
        "unit_no": "0101",
        "bedrooms": 2,
        "rent_cents": 247500,
        "occ": "Y",
        "updated": "2026-12-05",
    },
    {
        "prop_code": "HRB",
        "unit_no": "0105",
        "bedrooms": 1,
        "rent_cents": 199000,
        "occ": "Y",
        "updated": "2026-12-05",
    },
    {
        "prop_code": "ELM",
        "unit_no": "A-4",
        "bedrooms": 2,
        "rent_cents": 231000,
        "occ": "N",
        "updated": "2026-12-05",
    },
    {
        "prop_code": "ELM",
        "unit_no": "A-1",
        "bedrooms": 3,
        "rent_cents": 312500,
        "occ": "Y",
        "updated": "2026-12-05",
    },
    {
        "prop_code": "MKT",
        "unit_no": "0012",
        "bedrooms": 0,
        "rent_cents": 174500,
        "occ": "N",
        "updated": "2026-12-05",
    },
    {
        "prop_code": "MKT",
        "unit_no": "0013",
        "bedrooms": 1,
        "rent_cents": -5000,
        "occ": "Y",
        "updated": "2026-12-05",
    },
    {
        "prop_code": "XXX",
        "unit_no": "1",
        "bedrooms": 1,
        "rent_cents": 100000,
        "occ": "Y",
        "updated": "2026-12-05",
    },
]

FEED_C = """MKT|0013|1 Bedroom|1.895,00|occupied|Dec 7 2026
MKT|0014|2 Bedroom|2.340,00|occupied|Dec 7 2026
HRB|0102|1 Bedroom|2.010,00|occupied|Dec 7 2026
ELM|A-5|Studio|1.540,00|vacant|Dec 7 2026
ELM|A-6|Studio||vacant|Dec 7 2026
"""

FEEDS = {
    "a": {
        "label": "Vendor A: spreadsheet export",
        "format": "CSV, one header, dollar strings, US dates, free-text status",
    },
    "b": {
        "label": "Vendor B: JSON API",
        "format": "JSON, rent in cents, property codes, Y/N occupancy",
    },
    "c": {"label": "Vendor C: pipe file", "format": "no header, European decimals, long dates"},
}


def raw_rows(feed: str) -> list[dict]:
    if feed == "a":
        return [dict(r, _line=i) for i, r in enumerate(csv.DictReader(io.StringIO(FEED_A)), 2)]
    if feed == "b":
        return [dict(r, _line=i) for i, r in enumerate(FEED_B, 1)]
    if feed == "c":
        cols = ["prop", "unit", "beds", "rent", "status", "asof"]
        rows = csv.reader(io.StringIO(FEED_C), delimiter="|")
        return [dict(zip(cols, r, strict=True), _line=i) for i, r in enumerate(rows, 1)]
    raise KeyError(feed)


def raw_text(feed: str) -> str:
    return {"a": FEED_A, "b": json.dumps(FEED_B, indent=1), "c": FEED_C}[feed]

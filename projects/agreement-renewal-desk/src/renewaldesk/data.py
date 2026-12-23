"""Invented sample territory."""

from datetime import date

AS_OF = date(2027, 1, 4)
QUARTER_TARGET = 900_000

# suite rows: name, licences bought, licences in use, annual value, contract end
ACCOUNTS = [
    ("harbor", "Harbor Regional Health", "Healthcare", "CIO", [
        ("Networking", 1200, 610, 214_000, date(2027, 3, 31)),
        ("Security", 3000, 1020, 168_000, date(2027, 3, 31)),
    ]),
    ("keystone", "Keystone County Schools", "Education", "CTO", [
        ("Networking", 900, 760, 132_000, date(2027, 2, 26)),
        ("Security", 4000, 2900, 96_000, date(2027, 8, 14)),
        ("Collaboration", 1500, 1010, 74_000, date(2027, 11, 30)),
    ]),
    ("atlas", "Atlas Freight Group", "Logistics", "VP Infrastructure", [
        ("Networking", 640, 602, 118_000, date(2027, 6, 30)),
        ("Security", 1800, 1710, 101_000, date(2027, 9, 15)),
        ("Collaboration", 800, 690, 39_000, date(2028, 1, 31)),
        ("Data center", 120, 110, 87_000, date(2027, 5, 21)),
    ]),
    ("summit", "Summit Mutual Insurance", "Financial services", "CIO", [
        ("Security", 2200, 2100, 143_000, date(2027, 10, 1)),
    ]),
    ("lakeshore", "Lakeshore Manufacturing", "Manufacturing", "VP IT", [
        ("Networking", 480, 350, 79_000, date(2027, 6, 4)),
        ("Collaboration", 1100, 520, 46_000, date(2027, 6, 4)),
    ]),
    ("bluepoint", "Bluepoint City Utilities", "Public sector", "CTO", [
        ("Security", 950, 640, 58_000, date(2028, 3, 15)),
    ]),
]

OPENING_PIPELINE = {"summit": "Commit", "atlas": "Design", "keystone": "Qualify"}

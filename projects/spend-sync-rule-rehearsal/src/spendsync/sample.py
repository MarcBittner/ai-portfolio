"""An invented month of spend. The ledger is what the live rules really posted, with one nightly run sent twice."""
from datetime import date

from .engine import replay
from .model import Account, Book, Booking, Card, Move, Rules

ACCOUNTS = """
1400 asset Prepaid travel
1500 asset Equipment
2100 clearing Card and travel clearing
6110 expense Software
6115 expense Software (old, closed)
6120 expense Office supplies
6130 expense Small equipment
6210 expense Airfare
6220 expense Hotels
6230 expense Ground travel
6240 expense Meals
6310 expense Advertising
6410 expense Training
9999 expense Suspense
"""
PEOPLE = """
E-101 2024-02-01 Sales
E-102 2024-05-01 Sales
E-103 2024-09-01 Support
E-103 2026-12-14 Sales
E-104 2025-01-15 Engineering
E-105 2025-03-01 Engineering
E-105 2027-01-01 Support
E-106 2025-06-01 Marketing
E-107 2025-08-01 Finance
E-108 2025-10-01 Support
E-108 2026-12-07 Engineering
"""
# id, day, person, merchant, kind, amount, team in the card tool
CARDS = """
C-2009 2026-11-19 E-101 Bluefin Air | airline | 486.20 Sales
C-2014 2026-11-24 E-106 Adler Print Works | advertising | 740.00 Marketing
C-2101 2026-12-01 E-104 Nimbus Repos | software | 1890.00 Engineering
C-2102 2026-12-01 E-107 Ledgerline | software | 640.00 Finance
C-2103 2026-12-02 E-101 Bluefin Air | airline | 612.40 Sales
C-2104 2026-12-02 E-106 Signal Ads | advertising | 4200.00 Marketing
C-2105 2026-12-02 E-103 Corner Bistro | meals | 86.50 Support
C-2106 2026-12-03 E-105 Paper and Pin | office | 128.75 Engineering
C-2107 2026-12-03 E-102 Harbour Rooms | hotel | 938.00 Sales
C-2108 2026-12-04 E-108 Deskmate | software | 310.00 Support
C-2109 2026-12-07 E-104 Forge Hardware | hardware | 3480.00 Engineering
C-2110 2026-12-08 E-108 Nimbus Repos | software | 420.00 Support
C-2111 2026-12-08 E-102 Bluefin Air | airline | 1284.60 Sales
C-2112 2026-12-09 E-105 Forge Hardware | hardware | 219.00 Engineering
C-2113 2026-12-09 E-106 Signal Ads | advertising | 3650.00 Marketing
C-2114 2026-12-10 E-103 Harbour Rooms | hotel | 412.00 Support
C-2115 2026-12-11 E-108 Tracewise | software | 960.00 Support
C-2116 2026-12-14 E-101 Corner Bistro | meals | 214.30 Sales
C-2117 2026-12-15 E-103 Bluefin Air | airline | 733.10 Support
C-2118 2026-12-15 E-107 Ledgerline | software | 640.00 Finance
C-2119 2026-12-16 E-103 Lumen Courses | training | 890.00 Support
C-2120 2026-12-17 E-104 Harbour Rooms | hotel | 1105.00 Engineering
C-2121 2026-12-17 E-105 Tracewise | software | 1440.00 Engineering
C-2122 2026-12-18 E-102 Bluefin Air | airline | 655.00 Sales
C-2123 2026-12-18 E-106 Adler Print Works | advertising | 1120.00 Marketing
C-2124 2026-12-21 E-103 Corner Bistro | meals | 142.80 Support
C-2125 2026-12-21 E-101 Northway Cars | car rental | 276.90 Sales
C-2126 2026-12-22 E-108 Paper and Pin | office | 74.20 Support
"""
# id, booked, travel, person, supplier, kind, amount, team in the travel tool, note
BOOKINGS = """
T-701 2026-11-18 2026-11-24 E-101 Bluefin Air | flight | 486.20 Sales
T-711 2026-12-01 2026-12-08 E-101 Bluefin Air | flight | 612.40 Sales
T-712 2026-12-02 2026-12-09 E-102 Harbour Rooms | hotel | 938.00 Sales
T-713 2026-12-09 2026-12-15 E-103 Harbour Rooms | hotel | 412.00 Support
T-714 2026-12-14 2026-12-17 E-103 Bluefin Air | flight | 733.10 Support
T-715 2026-12-16 2027-01-12 E-104 Harbour Rooms | hotel | 1105.00 Engineering
T-716 2026-12-17 2027-01-19 E-102 Bluefin Air | flight | 655.00 Sales
T-717 2026-12-10 2026-12-16 E-107 Quay Hotel | hotel | 520.00 Finance
T-718 2026-12-11 2026-12-18 E-106 Bluefin Air | flight | 398.00 Marketing cancelled
"""
LIVE = Rules(merchants={"Nimbus Repos": "6110", "Ledgerline": "6110", "Deskmate": "6110", "Signal Ads": "6310", "Adler Print Works": "6310",
                        "Corner Bistro": "6240", "Paper and Pin": "6120", "Bluefin Air": "6210", "Harbour Rooms": "6220", "Northway Cars": "6230", "Forge Hardware": "6130"})
SENT_TWICE = {"2026-12-02"}
# The draft on the table fixes most of it and holds the usual trap: dropping travel cards also drops trips that were booked elsewhere.
DRAFT = LIVE.model_copy(update={"double": "travel_merchants", "team": "hr_on_date", "key": "source", "cancelled": "reverse", "later_trips": "prepaid", "equipment": "limit"})


def _rows(text: str) -> list[list[str]]:
    return [[p.strip() for p in line.split("|")] for line in text.strip().splitlines()]


def _cents(text: str) -> int:
    return round(float(text) * 100)


def sample() -> Book:
    accounts = []
    for (line,) in _rows(ACCOUNTS):
        number, kind, name = line.split(" ", 2)
        accounts.append(Account(id=number, kind=kind, name=name, active="closed" not in name))
    people = [Move(person=p, start=d, team=t) for ((p, d, t),) in ([r[0].split()] for r in _rows(PEOPLE))]
    cards = []
    for head, kind, tail in _rows(CARDS):
        id_, day, person, merchant = head.split(" ", 3)
        amount, team = tail.split()
        cards.append(Card(id=id_, date=day, person=person, merchant=merchant, kind=kind, amount=_cents(amount), team=team))
    bookings = []
    for head, kind, tail in _rows(BOOKINGS):
        id_, day, travel, person, supplier = head.split(" ", 4)
        amount, team, *note = tail.split()
        bookings.append(Booking(id=id_, date=day, travel=travel, person=person, supplier=supplier, kind=kind, amount=_cents(amount), team=team, cancelled=bool(note)))
    book = Book(today=date(2027, 1, 5), period="2026-12", accounts=accounts, people=people, cards=cards, bookings=bookings, ledger=[], live=LIVE, draft=DRAFT)
    days = {x.id: x.date.isoformat() for x in [*cards, *bookings]}
    ledger = []
    for line in replay(book, LIVE):
        ledger.append(line.model_copy(update={"run": f"sync {days[line.ref]}"}))
        if days[line.ref] in SENT_TWICE and line.ref.startswith("C-"):
            ledger.append(line.model_copy(update={"run": f"sync {days[line.ref]}, sent again"}))
    return book.model_copy(update={"ledger": ledger})

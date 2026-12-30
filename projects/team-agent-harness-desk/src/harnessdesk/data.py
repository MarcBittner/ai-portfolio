"""Made-up payments company. Amounts are integer cents."""
from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta

TODAY = date(2026, 1, 15)
YESTERDAY = TODAY - timedelta(days=1)
PARTNERS = {
    "P-HARBOR": ("Harbor Wallet", 35, 20),
    "P-KITE": ("Kite Exchange", 50, 0),
    "P-JUNIPER": ("Juniper Payroll", 20, 45),
    "P-MORROW": ("Morrow Market", 60, 10),
}
WATCHLIST = ["Orlan Petrakis", "Vessel Nine Holdings"]
SENDERS = ["Ada Quill", "Ben Ostrow", "Carla Nemeth", "Dario Finch", "Elin Sato", "Farid Amari", "Greta Lowe", "Hugo Brandt"]


def build() -> sqlite3.Connection:
    rng = random.Random(7)
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(
        "CREATE TABLE payments(id TEXT, partner TEXT, sender TEXT, cents INTEGER, day TEXT);"
        "CREATE TABLE settlement(ref TEXT, payment_id TEXT, cents INTEGER, day TEXT);"
    )
    day = YESTERDAY.isoformat()
    pays = []
    for i in range(1, 121):
        sender = SENDERS[rng.randrange(len(SENDERS))]
        pays.append([f"PAY-{1000 + i}", list(PARTNERS)[rng.randrange(4)], sender, rng.randrange(1_500, 400_000), day])
    # planted cases the rules must find
    pays[11][2:4] = ["Orlan Petrakis", 82_000]
    pays[37][3] = 1_250_000
    pays[64][2:4] = ["Orlan  PETRAKIS", 9_900]
    pays[88][3] = 980_000
    db.executemany("INSERT INTO payments VALUES(?,?,?,?,?)", pays)
    lines = []
    for i, p in enumerate(pays):
        cents = p[3]
        if i == 5:
            continue
        if i == 23:
            cents -= 2_500
        if i == 51:
            cents -= 3
        lines.append([f"BNK-{5000 + i}", p[0], cents, day])
        if i == 70:
            lines.append([f"BNK-{9000 + i}", p[0], cents, day])
    db.executemany("INSERT INTO settlement VALUES(?,?,?,?)", lines)
    db.commit()
    return db

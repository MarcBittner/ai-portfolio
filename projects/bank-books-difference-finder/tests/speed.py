"""Times the pairing SQL on a large made-up month, with and without the index on amount and day.

    PYTHONPATH=src python tests/speed.py [lines]
"""

import random
import sys

from helpers import files

from bankbooks import engine


def month(size):
    rng = random.Random(5)
    bank, books = [], []
    for i in range(size):
        day = rng.randint(1, 26)
        cents = -rng.randrange(1_000, 5_000_000, 5)
        number = 10_000 + i if i % 4 == 0 else None
        books.append((day, "check" if number else "debit", number, f"Supplier {i % 97}", cents))
        bank.append((day + rng.randint(0, 5), number, cents))
    return files(bank, books)


def main(size):
    bank, books = month(size)
    settings = [("main", "MDY", "2000-01-01")]
    original = engine._script
    for label, drop in (("with", ""), ("without", "CREATE INDEX book_m_amount_day ON book_m (amount, day);")):
        engine._script = lambda name, drop=drop: original(name).replace(drop, "") if drop else original(name)
        result = engine.execute(bank, books, settings, 4, "2026-12")
        pair = next(step for step in result["steps"] if step["name"] == "Pair")
        print(f"{size} lines, {label} the index: pairing {pair['ms'] / 1000:.2f} s, {pair['rows_out']} paired")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 50_000)

"""Loads the sales files into SQLite. The rules that hold a line are SQL; raw lines are never changed."""

import json
import re
import sqlite3
from pathlib import Path

from breadrows.maker import BREADS, OFFER_PRICE, PAGE_SHOPS, PRICE, slug

SCHEMA = """
CREATE TABLE raw(shop TEXT, day TEXT, line INTEGER, text TEXT);
CREATE TABLE parts(shop TEXT, day TEXT, line INTEGER, text TEXT, n INTEGER,
  d TEXT, hour TEXT, bread TEXT, qty TEXT, price TEXT, amount TEXT);
CREATE TABLE prices(shop TEXT, day TEXT, bread TEXT, cents INTEGER);
CREATE TABLE closing(shop TEXT, day TEXT, lines INTEGER, loaves INTEGER, cents INTEGER, text TEXT);
CREATE TABLE held(shop TEXT, day TEXT, line INTEGER, text TEXT, reason TEXT, bread TEXT);
CREATE TABLE clean(shop TEXT, day TEXT, line INTEGER, hour TEXT, bread TEXT, qty INTEGER, cents INTEGER);
CREATE INDEX i_prices ON prices(shop, day, bread);
CREATE INDEX i_raw ON raw(shop, day, text);
"""

WHOLE = "({f} <> '' AND ltrim({f}, '-') GLOB '[0-9]*' AND ltrim({f}, '-') NOT GLOB '*[^0-9]*')"
MONEY = "(ltrim({f}, '-') GLOB '[0-9]*.[0-9][0-9]' AND ltrim({f}, '-') NOT GLOB '*[^0-9.]*')"
CENTS = "CAST(ROUND(CAST({f} AS REAL) * 100) AS INTEGER)"

# The first rule that matches gives the reason.
RULES = f"""
INSERT INTO held
SELECT shop, day, line, text, reason,
       CASE WHEN n IN (6, 7) AND bread IN (SELECT bread FROM prices p
            WHERE p.shop = q.shop AND p.day = q.day) THEN bread END
FROM (SELECT p.*, CASE
  WHEN n <> 6 THEN 'It does not have the six parts of a sales line.'
  WHEN d <> day THEN 'Its date is not the date of the file.'
  WHEN NOT EXISTS (SELECT 1 FROM prices x WHERE x.shop = p.shop AND x.day = p.day AND x.bread = p.bread)
    THEN 'No bread has this name.'
  WHEN NOT {WHOLE.format(f="qty")} OR CAST(qty AS INTEGER) = 0 THEN 'The quantity is not a whole number.'
  WHEN NOT {MONEY.format(f="price")} OR NOT {MONEY.format(f="amount")}
    THEN 'The price or the amount is not written as money.'
  WHEN {CENTS.format(f="price")} <> (SELECT cents FROM prices x
       WHERE x.shop = p.shop AND x.day = p.day AND x.bread = p.bread)
    THEN 'The price is not the price of this bread on this day.'
  WHEN CAST(qty AS INTEGER) * {CENTS.format(f="price")} <> {CENTS.format(f="amount")}
    THEN 'Quantity times price is not the amount.'
  WHEN EXISTS (SELECT 1 FROM raw r WHERE r.shop = p.shop AND r.day = p.day AND r.text = p.text
       AND r.line < p.line) THEN 'The same line is already in this file.'
  END AS reason
FROM parts p) q
WHERE reason IS NOT NULL;

INSERT INTO clean
SELECT shop, day, line, hour, bread, CAST(qty AS INTEGER), {CENTS.format(f="price")}
FROM parts p WHERE NOT EXISTS
  (SELECT 1 FROM held h WHERE h.shop = p.shop AND h.day = p.day AND h.line = p.line);
"""

TOTAL = re.compile(r"TOTAL;(\d+);(-?\d+);(-?\d+)\.(\d\d)")


class Book:
    def __init__(self, db, offers, shops):
        self.db, self.offers, self.shops = db, offers, shops

    def _rows(self, sql, args=()):
        return [dict(r) for r in self.db.execute(sql, args)]

    def raw(self):
        return self._rows("SELECT * FROM raw ORDER BY shop, day, line")

    def held(self):
        return self._rows("SELECT * FROM held ORDER BY shop, day, line")

    def clean(self):
        return self._rows("SELECT * FROM clean ORDER BY shop, day, line")

    def closing(self):
        """(shop, day) -> (lines, loaves, cents), or None where the till's total cannot be read."""
        return {(r["shop"], r["day"]): None if r["lines"] is None else (r["lines"], r["loaves"], r["cents"])
                for r in self._rows("SELECT * FROM closing")}

    def prices(self):
        found = {}
        for r in self._rows("SELECT * FROM prices"):
            found.setdefault((r["shop"], r["day"]), {})[r["bread"]] = r["cents"]
        return found


def _shop_names(folder):
    offers = json.loads((folder / "offers.json").read_text())
    if folder.name == "page":
        return [s for s in PAGE_SHOPS if s in offers], offers
    return sorted(offers, key=lambda s: int(s.split()[-1])), offers


def load(folder):
    folder = Path(folder)
    shops, offers = _shop_names(folder)
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    offers = {shop: {tuple(x.split(";")) for x in offers[shop]} for shop in shops}
    for shop in shops:
        day, line = None, 0
        for text in (folder / f"{slug(shop)}.txt").read_text().splitlines():
            kind, _, rest = text.partition(";")
            if kind == "FILE":
                day, line = rest, 0
                db.executemany("INSERT INTO prices VALUES (?,?,?,?)", [
                    (shop, day, b, OFFER_PRICE[b] if (day, b) in offers[shop] else PRICE[b])
                    for b in BREADS])
            elif kind == "TOTAL":
                m = TOTAL.fullmatch(text)
                values = (None, None, None)
                if m:
                    sign = -1 if m[3].startswith("-") else 1
                    values = (int(m[1]), int(m[2]), sign * (abs(int(m[3])) * 100 + int(m[4])))
                db.execute("INSERT INTO closing VALUES (?,?,?,?,?,?)", (shop, day, *values, text))
            else:
                f = text.split(";")
                six = (f + [""] * 6)[:6]
                db.execute("INSERT INTO raw VALUES (?,?,?,?)", (shop, day, line, text))
                db.execute("INSERT INTO parts VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                           (shop, day, line, text, len(f), *six))
                line += 1
    db.executescript(RULES)
    db.commit()
    return Book(db, offers, shops)

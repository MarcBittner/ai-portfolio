"""Writes one prompt per shop with held lines. The prompt never holds a closing total,
a right answer or the kind of fault."""

from breadrows import loader, maker

HEAD = """A bakery till writes one sales line per bread and hour. After a till update some lines are broken.
Read each broken line below.

A good line is: date;hour;bread;quantity;unit price;amount
Example: 2026-09-30;08;Farm White;6;3.60;21.60
The date is the day of the file. Hours are 07 to 11. Money has a point and two decimals.
A return of loaves is a line with a negative quantity and a negative amount.
"""

TAIL = """
For each broken line, give the sale or sales it stands for, as JSON:
{"1": [{"hour": "08", "bread": "Farm White", "qty": 6, "price": "3.60", "amount": "21.60"}], "2": "cannot read"}

- Use only bread names from the price list of that day.
- A line can stand for more than one sale: give each.
- If the line stands for no sale of its own, give [].
- If you cannot read it for sure, give "cannot read". Do not guess.
Answer with the JSON object only, with one entry for each numbered line.
"""


def prompt(book, shop):
    held = [r for r in book.held() if r["shop"] == shop]
    prices = book.prices()
    above = {(r["day"], r["line"]): r["text"] for r in book.raw() if r["shop"] == shop}
    text = [HEAD]
    for day in sorted({r["day"] for r in held}):
        text.append(f"File of {day}. Prices on this day: " + ", ".join(
            f"{b} {maker.money(prices[shop, day][b])}" for b in maker.BREADS))
        for number, row in enumerate(held, 1):
            if row["day"] == day:
                text.append(f"  line above {number} (for context): "
                            f"{above.get((day, row['line'] - 1), '(start of file)')}")
                text.append(f"  {number}: {row['text']}")
        text.append("")
    return "\n".join(text) + TAIL


def main():
    for name in ("page", "check1", "check2"):
        book = loader.load(maker.DATA / name)
        folder = maker.DATA / "prompts" / name
        folder.mkdir(parents=True, exist_ok=True)
        for shop in book.shops:
            if any(r["shop"] == shop for r in book.held()):
                (folder / f"{maker.slug(shop)}.txt").write_text(prompt(book, shop))


if __name__ == "__main__":
    main()

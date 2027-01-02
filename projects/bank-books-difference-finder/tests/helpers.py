"""Small hand-made month files for the tests."""

from bankbooks import engine


def files(bank, books, opening=100_000, order="MDY", month=12):
    """bank: (day, check_no, cents[, text]); books: (day, kind, check_no, party, cents)."""

    def date(day):
        first, second = (day, month) if order == "DMY" else (month, day)
        return f"{first:02d}/{second:02d}/2026"

    def money(cents):
        return f"{'-' if cents < 0 else ''}{abs(cents) // 100}.{abs(cents) % 100:02d}"

    closing = opening + sum(row[2] for row in bank)
    bank_text = "type,date,description,check_no,amount\n"
    bank_text += f"OPENING,{date(1)},Opening balance,,{money(opening)}\n"
    for row in bank:
        day, number, cents = row[:3]
        text = row[3] if len(row) > 3 else "CHECK" if number else "ELECTRONIC PAYMENT"
        bank_text += f"LINE,{date(day)},{text},{number or ''},{money(cents)}\n"
    bank_text += f"CLOSING,{date(31)},Closing balance,,{money(closing)}\n"
    books_text = "entry_id,date,kind,check_no,party,amount\n"
    books_text += f"0,2026-{month:02d}-01,opening,,Opening balance,{money(opening)}\n"
    for i, (day, kind, number, party, cents) in enumerate(books, 1):
        books_text += f"{i},2026-{month:02d}-{day:02d},{kind},{number or ''},\"{party}\",{money(cents)}\n"
    return bank_text, books_text


def run(bank, books, rule, order="MDY", **kwargs):
    bank_text, books_text = files(bank, books, order=order, **kwargs)
    settings = [("main", order, "2000-01-01")]
    return engine.execute(bank_text, books_text, settings, rule, "2026-12")


def pairs(result):
    return {(p["bank_line"], p["entry_id"]) for p in result["pairs"]}

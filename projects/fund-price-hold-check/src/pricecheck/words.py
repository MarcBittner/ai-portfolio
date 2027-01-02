"""Plain sentences about a difference, built from its lines. Nothing here decides anything."""

from datetime import date
from decimal import Decimal

from .book import Line, Month, delivery_day
from .causes import NAMES, Part
from .engine import Candidate, Difference

ACCOUNTS = {
    "cash": "Money", "investments": "Value of shares held", "set_aside": "Cost set aside (a debt)",
    "expense": "Cost", "income": "Income", "gain_loss": "Gain or loss on shares",
}
KINDS = {
    "opening_cash": "Opening money", "money": "Payment", "trade": "Trade", "dividend": "Dividend",
    "split": "Share split", "holding": "Shares held", "set_aside": "Cost set aside", "closing_cash": "Closing money",
}


def money(value: Decimal) -> str:
    return f"{'-' if value < 0 else ''}${abs(value):,.2f}"


def number(value: Decimal) -> str:
    return f"{value:,}"


def day(value: date) -> str:
    return f"{value:%A, %B} {value.day}"


def _shares(value: Decimal) -> str:
    return f"{number(abs(value))} share{'' if abs(value) == 1 else 's'}"


def title(d: Difference) -> str:
    sides = {x.side for x in d.events}
    if d.kind == "price":
        held = {x.side: x for x in d.others}
        return f"{d.security} price: the bank says {held['bank'].price}, the books say {held['books'].price}"
    if d.kind == "shares":
        if not d.gap_shares:
            return f"{d.security} shares: a trade or split differs"
        more = "more" if d.gap_shares < 0 else "fewer"
        return f"{d.security}: the books show {_shares(d.gap_shares)} {more} than the bank"
    if d.kind == "dividend":
        bank = sum((x.amount for x in d.events if x.side == "bank"), Decimal(0))
        books = sum((x.amount for x in d.events if x.side == "books"), Decimal(0))
        if not bank:
            return f"{d.security} dividend: the books show {money(books)}, the bank shows nothing"
        return f"{d.security} dividend: the bank has {money(bank)}, the books have {money(books)}"
    amount = sum((x.amount for x in d.events), Decimal(0))
    verb = "paid" if amount < 0 else "received"
    if sides == {"bank"}:
        return f"The bank {verb} {money(abs(amount))} that the books do not show"
    if sides == {"books"}:
        return f"The books show {money(abs(amount))} {verb} that the bank does not"
    return f"A payment differs by {money(abs(d.gap_money))}"


def part(month: Month, p: Part) -> str:
    line: Line = p.lines[0]
    sec = line.security
    if p.cause == "trade_not_settled":
        verb = "bought" if line.shares > 0 else "sold"
        return (f"The fund {verb} {_shares(line.shares)} of {sec} on {day(line.date)}; the bank delivers them on "
                f"{day(delivery_day(line.date))}.")
    if p.cause == "dividend_not_paid":
        return f"The {sec} dividend of {money(line.amount)} is due {day(line.due)}; the bank has not received it yet."
    if p.cause == "set_aside_payment":
        return (f"This pays a cost the fund had already set aside (books line {p.lines[1].number}: "
                f"“{p.lines[1].text}”).")
    if p.cause == "cost_not_set_aside":
        if len(p.lines) == 2:
            bank, books = p.lines
            return (f"The bank paid {money(bank.amount)} of the {sec} dividend and kept back "
                    f"{money(books.amount - bank.amount)}; the books expect {money(books.amount)}.")
        return f"This is a cost of {money(-line.amount)} that nobody had set aside."
    if p.cause == "booked_twice":
        what = {"trade": f"{sec} trade", "dividend": f"{sec} dividend", "split": f"{sec} split"}.get(line.kind,
                                                                                                    "payment")
        who = "The books have" if line.side == "books" else "The bank has"
        return f"{who} the same {what} twice."
    if p.cause == "split_one_side":
        who, other = ("bank", "books have") if line.side == "bank" else ("books", "bank has")
        return (f"The {who} added {_shares(line.shares)} of {sec} from a share split (each old share becomes "
                f"more shares); the {other} not.")
    bank, books = p.lines
    old, new = (bank, books) if bank.due < month.month_end else (books, bank)
    who = "bank still uses" if old is bank else "books still use"
    return (f"The {who} the {sec} price of {day(old.due)} ({old.price}); the price of "
            f"{day(month.month_end)} is {new.price}.")


def cause(month: Month, c: Candidate) -> dict:
    said = [part(month, p) for p in c.parts]
    sentences = [f"{s.removesuffix('.')}, for each of {said.count(s)} entries." if said.count(s) > 1 else s
                 for s in dict.fromkeys(said)]
    if c.bank_wrong:
        sentences.append("The bank is the one that is wrong or behind, so the price does not move.")
    return {
        "name": " and ".join(NAMES[x] for x in c.causes),
        "text": " ".join(sentences),
        "entry": [{"account": ACCOUNTS[p.account], "debit": money(p.debit) if p.debit else "",
                   "credit": money(p.credit) if p.credit else ""} for p in c.entry],
    }


def paper(d: Difference) -> str:
    """The one document that tells the first two causes apart."""
    if d.status != "asked":
        return ""
    sets = [set(c.causes) for c in d.candidates]
    apart = sets[0] ^ sets[1]
    if apart == {"set_aside_payment", "cost_not_set_aside"}:
        return "The invoice, and the period it is for."
    if "booked_twice" in apart:
        kind = d.events[0].kind
        if kind == "trade":
            return "The broker's trade confirmations: they show whether there was one trade or two."
        if kind == "dividend":
            return "The company's dividend notice: it shows whether there is one dividend or two."
        return "The bank's detail for these payments: it shows whether there is one payment or two."
    if not apart:
        return "The invoice: it says which of the costs set aside it bills."
    return "The document behind these lines."


def open_note(month: Month, d: Difference) -> str:
    if d.status != "open":
        return ""
    if d.late:
        for x in d.events:
            if x.side == "books" and x.kind == "trade" and delivery_day(x.date) <= month.month_end:
                return (f"The trade of {day(x.date)} should have been delivered on {day(delivery_day(x.date))}. "
                        "It is late, not under way. None of the seven causes explains a late trade.")
            if x.side == "books" and x.kind == "dividend" and x.due <= month.month_end:
                return (f"The dividend was due {day(x.due)} and the bank does not show it. It is late. "
                        "None of the seven causes explains that.")
    return "None of the seven causes adds up on these lines. It goes to the accountant."

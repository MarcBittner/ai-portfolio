from pricecheck import engine

HEAD = "line,date,kind,security,shares,price,amount,ref,due,text\n"


def money(amount, ref="", date="2026-12-15", text="payment"):
    return f"{date},money,,,,{amount},{ref},,{text}"


def trade(sec, shares, price, date, ref=""):
    return f"{date},trade,{sec},{shares},{price},{-shares * float(price):.2f},{ref},,trade"


def div(sec, amount, date, due, ref=""):
    return f"{date},dividend,{sec},,,{amount},{ref},{due},dividend"


def split(sec, shares, date="2026-12-31", ref=""):
    return f"{date},split,{sec},{shares},,,{ref},,split 2 for 1"


def hold(sec, shares, price, priced="2026-12-31"):
    return f"2026-12-31,holding,{sec},{shares},{price},,,{priced},position"


def aside(amount, text="Audit fee"):
    return f"2026-12-31,set_aside,,,,{amount},,,{text}"


def table(rows):
    return HEAD + "".join(f"{i},{row}\n" for i, row in enumerate(rows, 1))


def month(bank, books, shares_out="100000"):
    meta = {"fund": "Test Fund", "month_end": "2026-12-31", "shares_out": shares_out}
    return engine.month(meta, table(bank), table(books))


def run(bank, books, answer=None, **kw):
    return engine.analyse(month(bank, books, **kw), answer)

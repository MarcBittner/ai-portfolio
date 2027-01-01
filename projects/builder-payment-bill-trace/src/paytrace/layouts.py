"""Turns made-up facts into the text of a paper. Used by the sample data only; the checks never see facts."""

from datetime import date

LINE_NAMES = {"framing": "Framing", "roof": "Roof", "plumbing": "Plumbing", "wiring": "Wiring",
              "windows": "Windows", "site": "Site costs"}


def money(cents: int) -> str:
    return f"${cents // 100:,}.{cents % 100:02d}"


def long_date(day: date) -> str:
    return f"{day:%B} {day.day}, {day.year}"


def slash_date(day: date) -> str:
    return f"{day.month:02d}/{day.day:02d}/{day.year}"


def short_date(day: date) -> str:
    return f"{day.day} {day:%b} {day.year}"


def scan(text: str) -> str:
    """A bad scan: every zero that follows another digit or a separator in a figure comes out as the letter O."""
    out = list(text)
    for i, ch in enumerate(out):
        if ch == "0" and i and (out[i - 1].isdigit() or out[i - 1] in ",.O/-"):
            out[i] = "O"
    return "".join(out)


def bill(b: dict, layout: str) -> str:
    rows, total = b["lines"], sum(c for _, c in b["lines"])
    trade, number, place, start, end = b["trade"], b["number"], b["place"], b["from"], b["to"]
    note = f"\n{b['note']}\n" if b.get("note") else ""
    before = f"Billed before on this contract: {money(b['billed_before'])}\n" if b.get("billed_before") else ""
    if layout == "table":
        body = "\n".join(f"{t:<46}{money(c):>12}" for t, c in rows)
        text = (f"{trade.upper()}\n{trade}\nINVOICE {number}\n\nWork at: {place}\n"
                f"Work done from {long_date(start)} to {long_date(end)}\n\n{'Description':<46}{'Amount':>12}\n"
                f"{body}\n{'':<46}{'-' * 12}\n{'TOTAL DUE':<46}{money(total):>12}\n{before}{note}")
    elif layout == "letter":
        body = "\n".join(f"- {t}: {money(c)}" for t, c in rows)
        text = (f"{trade}\nBill number {number}\n\nFor our work at {place}, carried out between {short_date(start)} "
                f"and {short_date(end)}, we charge:\n\n{body}\n\nThe sum payable on this bill is {money(total)}.\n"
                f"{before}{note}")
    elif layout == "fields":
        body = "\n".join(f"Item {i}: {t} | {money(c)}" for i, (t, c) in enumerate(rows, 1))
        text = (f"From: {trade}\nDocument: bill\nRef: {number}\nSite: {place}\nStart: {slash_date(start)}\n"
                f"Finish: {slash_date(end)}\n{body}\nBill total: {money(total)}\n{before}{note}")
    else:
        body = "\n".join(f"{money(c):>11}  {t}" for t, c in rows)
        text = (f"** {trade} **\nNo. {number}\nJob address {place}\nDates worked {slash_date(start)} - "
                f"{slash_date(end)}\n\n{body}\n{money(total):>11}  TOTAL\n{before}{note}")
    return scan(text) if b.get("scanned") else text


def request(r: dict) -> str:
    rows = "\n".join(
        f"{LINE_NAMES[line]:<12}{money(cents):>13}   bill {', '.join(numbers)}" for line, cents, numbers in r["lines"]
    )
    moved = "".join(
        f"\nWe have moved {money(c)} of the budget from {LINE_NAMES[a]} to {LINE_NAMES[b]}." for a, b, c in r["moved"]
    )
    gross = sum(c for _, c, _ in r["lines"])
    kept = sum((c * 10 + 50) // 100 for _, c, _ in r["lines"])
    return (f"PAYMENT REQUEST {r['number']}\nFrom: {r['builder']}\nHouse: {r['place']}\nDate: {long_date(r['date'])}\n\n"
            f"{'Budget line':<12}{'Work billed':>13}   Bills\n{rows}\n{'Together':<12}{money(gross):>13}\n"
            f"Less 10 percent kept back until the end: {money(kept)}\nWe ask to be paid now: {money(gross - kept)}{moved}\n")


def inspection(n: dict) -> str:
    return (f"INSPECTOR'S NOTE\nHouse: {n['place']}\nVisit on {long_date(n['date'])}\n\n"
            + "\n".join(sentence for _, _, sentence in n["items"]) + "\n")


def waiver(w: dict) -> str:
    return (f"WAIVER AND RELEASE ON PART PAYMENT (takes effect once the money has arrived)\n"
            f"Tradesperson: {w['trade']}\nHouse: {w['place']}\nPayment of: {money(w['amount'])}\n"
            f"Covers work done through: {long_date(w['through'])}\n\n"
            f"When this payment has been received, we give up our claim on the house for that work.\n"
            f"Signed for {w['trade']}\n")


def paper(pid: str, kind: str, title: str, text: str) -> dict:
    return {"id": pid, "kind": kind, "title": title, "text": text}

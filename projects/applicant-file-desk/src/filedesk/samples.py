"""Made-up applicants. Layouts and faults are built here; the engine never sees these parameters."""
from datetime import date, timedelta

PAYDAYS = (date(2026, 11, 20), date(2026, 12, 4))


def d(cents: int) -> str:
    return f"{cents / 100:,.2f}"


def us(day: date) -> str:
    return day.strftime("%m/%d/%Y")


def stub(layout: str, name: str, employer: str, pay: date, gross: int, ded: int, net: int, ytd: int) -> str:
    if layout == "plain":
        return f"PAY STUB\nEmployer: {employer}\nEmployee: {name}\nPay frequency: biweekly\nPay date: {pay}\nGross pay: {d(gross)}\nTotal deductions: {d(ded)}\nNet pay: {d(net)}\nYTD gross: {d(ytd)}"
    if layout == "payroll":
        return f"EARNINGS STATEMENT\nCompany: {employer}\nEmployee name: {name}\nSchedule: every two weeks\nCheck date: {us(pay)}\nTotal earnings ........ ${d(gross)}\nWithholdings .......... ${d(ded)}\nTake-home pay ......... ${d(net)}\nYear-to-date earnings . ${d(ytd)}"
    if layout == "columns":
        return f"{employer} payroll advice\nCompany: {employer}    Cycle: biweekly\nPaid to: {name}\nPaid on: {pay:%b %d, %Y}\nGross {d(gross)}    Deductions {d(ded)}    Net {d(net)}\nGross YTD {d(ytd)}"

    def eu(c):
        return d(c).replace(",", " ").replace(".", ",").replace(" ", ".")

    return f"SALARY SLIP\nEmployer: {employer}\nEmployee: {name}\nPay frequency: biweekly\nPay date: {pay:%d.%m.%Y}\nGross pay: {eu(gross)}\nTotal deductions: {eu(ded)}\nNet pay: {eu(net)}"


def bank(name: str, deposits: list[tuple[date, str, int]], closing_off: int = 0) -> str:
    opening, rent = 414_000, 145_000
    rows = sorted(deposits + [(date(2026, 11, 1), "Rent transfer", -rent), (date(2026, 12, 1), "Rent transfer", -rent)])
    body = "\n".join(f"{day}  {what}  {'+' if c > 0 else '-'}{d(abs(c))}" for day, what, c in rows)
    closing = opening + sum(c for _, _, c in rows) + closing_off
    return f"ACCOUNT STATEMENT 2026-10-01 to 2026-12-12\nAccount holder: {name}\nOpening balance: {d(opening)}\n{body}\nClosing balance: {d(closing)}"


def wages(name: str, gross: int = 240_000, layout: str = "plain", fault: str = "", employer: str = "Alder Street Bakery"):
    """Returns (documents, true monthly income in cents, should a person look)."""
    ded = gross * 22 // 100
    net = gross - ded
    shown_gross, shown_ded, shown_net, shown_name, days = gross, ded, net, name, PAYDAYS
    extra = gross * 35 // 100
    if fault == "gross raised":
        shown_gross += extra
    if fault == "stub rewritten":
        shown_gross, shown_net = gross + extra, net + extra
    if fault == "gross and deductions raised":
        shown_gross, shown_ded = gross + extra, ded + extra
    if fault == "someone else's stub":
        shown_name = "Jordan Pike"
    if fault == "old stubs":
        days = (date(2026, 9, 11), date(2026, 9, 25))
    paid = list(days)
    stubs = []
    for day in days:
        periods = (day - date(2026, 1, 9)).days // 14 + 1
        stubs.append(stub(layout, shown_name, employer, day, shown_gross, shown_ded, shown_net, gross * periods))
    amounts = [net, net]
    if fault == "all documents forged alike":
        stubs = [stub(layout, name, employer, day, gross + extra, ded, net + extra, (gross + extra) * ((day - date(2026, 1, 9)).days // 14 + 1)) for day in days]
        amounts = [net + extra] * 2
    if fault == "pay never deposited":
        paid = paid[:1]
    deposits = [(day, f"Direct deposit {employer}", a) for day, a in zip(paid, amounts, strict=False)]
    statement = bank(name, deposits)
    if fault == "statement line edited":
        statement = statement.replace(f"+{d(net)}", f"+{d(net + extra)}")
        stubs = [stub(layout, name, employer, day, gross + extra, ded, net + extra, (gross + extra) * ((day - date(2026, 1, 9)).days // 14 + 1)) for day in days]
    truth = round(gross * 26 / 12)
    return [*stubs, statement], truth, bool(fault) or layout == "european"


def benefit(name: str, monthly: int) -> str:
    return f"BENEFIT AWARD LETTER\nRecipient: {name}\nYour monthly benefit amount is ${d(monthly)}.\nEffective 2026-01-01."


def gig(name: str, platform: str, payouts: list[tuple[date, int]]) -> str:
    return f"PAYOUT STATEMENT\nPlatform: {platform}\nCourier: {name}\nPeriod: 2026-10-01 to 2026-11-30\n" + "\n".join(f"{day}  Weekly payout  {d(c)}" for day, c in payouts)


def gig_file(name: str, monthly_benefit: int, scale: int = 100, lost: int = 0):
    platform = "Parcel Hop"
    payouts = [(date(2026, 10, 2) + timedelta(weeks=w), (38_000 + (w * 3_713) % 11_000) * scale // 100) for w in range(9)]
    seen = payouts[: len(payouts) - lost]
    deposits = [(day + timedelta(days=1), f"{platform} payout", c) for day, c in seen]
    docs = [gig(name, platform, payouts)]
    if monthly_benefit:
        docs.append(benefit(name, monthly_benefit))
        deposits.append((date(2026, 12, 3), "Benefit payment", monthly_benefit))
    docs.append(bank(name, deposits))
    return docs, round(sum(c for _, c in payouts) / 2) + monthly_benefit, bool(lost)


def offer(name: str) -> tuple:
    return [f"OFFER OF EMPLOYMENT\nCandidate: {name}\nWe are pleased to offer you the role of technician. Your annual salary is $58,000.00, starting 2027-01-11.", bank(name, [])], 0, True


def _file(key, title, name, rent, built):
    return {"key": key, "title": title, "applicant": name, "rent": rent, "documents": built[0]}


FILES = [
    _file("rewritten", "Pay stubs rewritten", "Sam Okafor", 1500, wages("Sam Okafor", 228_000, "payroll", "stub rewritten")),
    _file("clean", "Salaried, all agrees", "Priya Nair", 1450, wages("Priya Nair", 250_000)),
    _file("gig", "Gig work and a benefit", "Dana Whitfield", 900, gig_file("Dana Whitfield", 114_300)),
    _file("forged_line", "Edited bank statement", "Luis Ortega", 1300, wages("Luis Ortega", 210_000, "columns", "statement line edited")),
    _file("offer", "Offer letter only", "Mei Tanaka", 1600, offer("Mei Tanaka")),
    _file("layout", "A layout it cannot read", "Ana Kovac", 1200, wages("Ana Kovac", 231_000, "european")),
]

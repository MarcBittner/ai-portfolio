"""Made-up deals. No person, lender or dealer here exists."""

AS_OF = "2026-12-15"


def _case(cid, title, blurb, expect, app, stub, license, utility, bureau):
    return {"id": cid, "title": title, "blurb": blurb, "expect": expect, "app": app,
            "docs": {"paystub": stub, "license": license, "utility": utility, "bureau": bureau}}


def _app(name, dob, ssn4, address, employer, income, housing, price, down, fees, book, term, apr):
    return {"name": name, "dob": dob, "ssn_last4": ssn4, "address": address, "employer": employer,
            "monthly_income": income, "monthly_housing": housing, "price": price, "down": down,
            "fees": fees, "book_value": book, "term_months": term, "apr": apr}


CASES = [
    _case(
        "clean", "Everything agrees", "Application and four documents tell one story.", "ready",
        _app("Rosa Delgado", "1988-04-12", "4417", "812 Alder Court, Millbrook", "Cedar Valley Clinic",
             5200, 1350, 27400, 4000, 1600, 26500, 72, 8.4),
        "Employee: Rosa Delgado\nEmployer: Cedar Valley Clinic\nPay frequency: biweekly\nPay date: 2026-12-04\n"
        "Pay periods to date: 25\nGross pay this period: 2,400.00\nDeductions: 612.00\nNet pay: 1,788.00\n"
        "Year-to-date gross: 60,000.00",
        "Name: Rosa Delgado\nDate of birth: 1988-04-12\nAddress: 812 Alder Court, Millbrook\nExpires: 2029-04-12",
        "Name: Rosa Delgado\nService address: 812 Alder Court, Millbrook\nStatement date: 2026-11-28",
        "Name: Rosa Delgado\nDate of birth: 1988-04-12\nSSN ends: 4417\nAddress on file: 812 Alder Court, Millbrook\n"
        "File opened: 2007-09\nSSN first reported: 2007-09\nOpen accounts: 6\nAuthorized user accounts: 0\n"
        "Monthly debt payments: 410\nFraud alert: none",
    ),
    _case(
        "income", "Income is overstated", "The form says $6,400 a month; the pay stub does not.", "ask",
        _app("Devon Pratt", "1993-08-02", "9021", "40 Quarry Lane, Fairport", "Lakeshore Freight",
             6400, 1200, 33900, 2000, 1900, 31000, 72, 11.9),
        "Employee: Devon Pratt\nEmployer: Lakeshore Freight\nPay frequency: biweekly\nPay date: 2026-12-04\n"
        "Pay periods to date: 25\nGross pay this period: 2,150.00\nDeductions: 498.00\nNet pay: 1,652.00\n"
        "Year-to-date gross: 53,750.00",
        "Name: Devon Pratt\nDate of birth: 1993-08-02\nAddress: 40 Quarry Lane, Fairport\nExpires: 2028-08-02",
        "Name: Devon Pratt\nService address: 40 Quarry Lane, Fairport\nStatement date: 2026-11-19",
        "Name: Devon Pratt\nDate of birth: 1993-08-02\nSSN ends: 9021\nAddress on file: 40 Quarry Lane, Fairport\n"
        "File opened: 2012-03\nSSN first reported: 2012-03\nOpen accounts: 5\nAuthorized user accounts: 0\n"
        "Monthly debt payments: 385\nFraud alert: none",
    ),
    _case(
        "identity", "Identity does not hold up", "A 44-year-old whose credit history is 14 months long.", "stop",
        _app("Calvin Mercer", "1982-06-19", "7730", "1500 Commerce Way #212, Northgate", "Summit Ridge Consulting",
             9800, 900, 48500, 9000, 2400, 47000, 72, 7.9),
        "Employee: Calvin Mercer\nEmployer: Summit Ridge Consulting\nPay frequency: monthly\nPay date: 2026-11-30\n"
        "Pay periods to date: 11\nGross pay this period: 9,800.00\nDeductions: 2,300.00\nNet pay: 7,500.00\n"
        "Year-to-date gross: 107,800.00",
        "Name: Calvin Mercer\nDate of birth: 1982-06-19\nAddress: 77 Birchwood Drive, Eastvale\nExpires: 2027-06-19",
        "Name: C. Mercer\nService address: 1500 Commerce Way #212, Northgate\nStatement date: 2026-12-01",
        "Name: Calvin Mercer\nDate of birth: 1982-06-19\nSSN ends: 7730\n"
        "Address on file: 1500 Commerce Way #212, Northgate\nFile opened: 2025-10\nSSN first reported: 2025-10\n"
        "Open accounts: 4\nAuthorized user accounts: 3\nMonthly debt payments: 220\nFraud alert: none",
    ),
    _case(
        "stub", "Pay stub arithmetic is wrong", "Gross, deductions, net and year-to-date do not add up.", "ask",
        _app("Imani Brooks", "1996-01-25", "3358", "9 Harbor Street, Unit 4, Easton", "Pinecrest Schools",
             5400, 1100, 24800, 3000, 1400, 24000, 66, 9.9),
        "Employee: Imani Brooks\nEmployer: Pinecrest Schools\nPay frequency: semimonthly\nPay date: 2026-11-30\n"
        "Pay periods to date: 22\nGross pay this period: 2,700.00\nDeductions: 640.00\nNet pay: 2,310.00\n"
        "Year-to-date gross: 38,500.00",
        "Name: Imani Brooks\nDate of birth: 1996-01-25\nAddress: 9 Harbor Street, Unit 4, Easton\nExpires: 2026-10-31",
        "Name: Imani Brooks\nService address: 9 Harbor Street, Unit 4, Easton\nStatement date: 2026-08-14",
        "Name: Imani Brooks\nDate of birth: 1996-01-25\nSSN ends: 3358\n"
        "Address on file: 9 Harbor Street, Unit 4, Easton\nFile opened: 2015-06\nSSN first reported: 2015-06\n"
        "Open accounts: 3\nAuthorized user accounts: 0\nMonthly debt payments: 260\nFraud alert: none",
    ),
]
BY_ID = {c["id"]: c for c in CASES}

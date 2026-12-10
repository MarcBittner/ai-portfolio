"""Labelled loan-file documents. All names and figures are made up."""

FIELDS = {
    "pay_stub": {"gross_pay": "Gross pay this period", "pay_frequency": "Pay frequency", "ytd_gross": "Year-to-date gross"},
    "w2": {"tax_year": "Tax year", "wages": "Box 1 wages"},
    "bank_statement": {"ending_balance": "Ending balance", "largest_deposit": "Largest single deposit"},
    "appraisal": {"appraised_value": "Appraised value", "effective_date": "Effective date"},
}


def _doc(did, kind, title, lines, truth):
    return {"id": did, "kind": kind, "title": title, "text": "\n".join(lines), "truth": truth}


DOCUMENTS = [
    _doc("stub-clean", "pay_stub", "Pay stub, clean",
         ["ACME FREIGHT - EARNINGS STATEMENT", "Employee: J. Rivera", "Pay frequency: biweekly",
          "Gross pay this period: 3,200.00", "Net pay this period: 2,418.55", "Year-to-date gross: 41,600.00"],
         {"gross_pay": "3,200.00", "pay_frequency": "biweekly", "ytd_gross": "41,600.00"}),
    _doc("stub-no-ytd", "pay_stub", "Pay stub, year-to-date cut off",
         ["NORTHSIDE CLINIC - PAY ADVICE", "Employee: A. Okafor", "Pay frequency: semi-monthly",
          "Net pay this period: 2,011.40", "Gross pay this period: 2,750.00", "Year-to-date gross: [page torn]"],
         {"gross_pay": "2,750.00", "pay_frequency": "semi-monthly", "ytd_gross": None}),
    _doc("w2-clean", "w2", "W-2",
         ["FORM W-2 WAGE AND TAX STATEMENT", "Tax year: 2025", "Employee: J. Rivera",
          "Box 1 wages: 81,904.12", "Box 2 federal tax withheld: 11,220.00", "Box 3 social security wages: 86,100.00"],
         {"tax_year": "2025", "wages": "81,904.12"}),
    _doc("w2-blurred", "w2", "W-2, wages box unreadable",
         ["FORM W-2 WAGE AND TAX STATEMENT", "Tax year: 2024", "Employee: A. Okafor",
          "Box 1 wages: [illegible]", "Box 2 federal tax withheld: 7,902.00", "Box 3 social security wages: 68,450.00"],
         {"tax_year": "2024", "wages": None}),
    _doc("bank-gift", "bank_statement", "Bank statement with a large deposit",
         ["FIRST HARBOR BANK - STATEMENT", "Account holder: J. Rivera", "Beginning balance: 12,410.22",
          "Largest single deposit: 25,000.00", "Total deposits: 31,400.00", "Ending balance: 39,877.03"],
         {"ending_balance": "39,877.03", "largest_deposit": "25,000.00"}),
    _doc("bank-page1", "bank_statement", "Bank statement, page 1 only",
         ["FIRST HARBOR BANK - STATEMENT (page 1 of 3)", "Account holder: A. Okafor", "Beginning balance: 8,030.10",
          "Total deposits: 6,120.00", "Ending balance: see page 3"],
         {"ending_balance": None, "largest_deposit": None}),
    _doc("appraisal", "appraisal", "Appraisal summary",
         ["UNIFORM RESIDENTIAL APPRAISAL - SUMMARY", "Property: 14 Alder Ct", "Contract price: 515,000",
          "Appraised value: 498,000", "Effective date: 2026-10-02"],
         {"appraised_value": "498,000", "effective_date": "2026-10-02"}),
    _doc("appraisal-draft", "appraisal", "Appraisal draft, value not yet set",
         ["UNIFORM RESIDENTIAL APPRAISAL - DRAFT", "Property: 9 Birch Way", "Contract price: 642,000",
          "Appraised value: pending site visit", "Effective date: 2026-11-18"],
         {"appraised_value": None, "effective_date": "2026-11-18"}),
]

BY_ID = {d["id"]: d for d in DOCUMENTS}

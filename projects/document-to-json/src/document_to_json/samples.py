"""Invented documents. Two carry planted mistakes so the checks have work to do."""

SAMPLES = {
    "Receipt": """Cedar Street Hardware
RECEIPT
Date: 2026-11-18
2 x Deck screws 1 lb @ 9.49 18.98
1 x Cordless drill bit set @ 24.00 24.00
4 x Sandpaper pack @ 3.25 13.00
Subtotal: $55.98
Sales tax (9.5%): $5.32
Total: $61.30
""",
    "Invoice": """Northwind Packaging Supply
INVOICE
Invoice number: NW-20931
Invoice date: November 2, 2026
Due date: December 2, 2026
PO number: PO-7741
200 x Mailer box 12x9x4 @ 0.84 168.00
50 x Packing tape roll @ 2.10 105.00
Subtotal: $273.00
Tax (8.0%): $21.84
Total due: $294.84
""",
    "Purchase order": """Harbor Lane Bakery
PURCHASE ORDER
PO number: PO-7741
Order date: 2026-10-28
Vendor: Northwind Packaging Supply
200 x Mailer box 12x9x4 @ 0.84 168.00
50 x Packing tape roll @ 2.10 105.00
Order total: $273.00
""",
    "Check (words disagree)": """Harbor Lane Bakery LLC
Check number: 1482
Date: 2026-12-01
Pay to the order of: Northwind Packaging Supply
Amount: $294.84
Amount in words: Two hundred forty-nine and 84/100 dollars
Memo: NW-20931
""",
    "W-2 (box 4 wrong)": """Form W-2 Wage and Tax Statement
Tax year: 2025
Employer: Harbor Lane Bakery LLC
Employee: Jordan Sample
1 Wages, tips, other compensation: 48,200.00
2 Federal income tax withheld: 4,910.00
3 Social security wages: 48,200.00
4 Social security tax withheld: 2,898.40
5 Medicare wages and tips: 48,200.00
6 Medicare tax withheld: 698.90
""",
}

"""Synthetic carrier feeds. Three sources, three shapes, deliberately messy."""

FEEDS: dict[str, list[dict]] = {
    "carrier_a_csv": [
        {"policy": "A-1001", "insured": "Harbor Bakery LLC", "cov": "GL", "limit": "1000000", "ded": "2500",
         "eff": "2026-01-01", "exp": "2027-01-01"},
        {"policy": "A-1001", "insured": "Harbor Bakery LLC", "cov": "PROP", "limit": "450000", "ded": "1000",
         "eff": "2026-01-01", "exp": "2027-01-01"},
        {"policy": "A-1002", "insured": "Ridge Plumbing Inc", "cov": "GL", "limit": "-500000", "ded": "5000",
         "eff": "2026-03-01", "exp": "2027-03-01"},
        {"policy": "A-1003", "insured": "Lumen Studio", "cov": "WC", "limit": "1000000", "ded": "0",
         "eff": "2026-02-15", "exp": "2025-02-15"},
    ],
    "carrier_b_json": [
        {"pol_no": "B-77-01", "named_insured": "Northgate Freight", "coverage_code": "COMM_AUTO",
         "limit_usd": 2000000, "deductible_usd": 10000, "period": {"from": "2026-06-01", "to": "2027-06-01"}},
        {"pol_no": "B-77-02", "named_insured": "Northgate Freight", "coverage_code": "CGL",
         "limit_usd": 1000000, "deductible_usd": None, "period": {"from": "2026-06-01", "to": "2027-06-01"}},
        {"pol_no": "B-77-03", "named_insured": "Pine Dental Group", "coverage_code": "PROF_LIAB",
         "limit_usd": 3000000, "deductible_usd": 15000, "period": {"from": "2026-09-01", "to": "2027-09-01"}},
    ],
    "carrier_c_acord": [
        {"PolicyNumber": "C-5500", "InsuredName": "Sunrise Cafe", "CoverageCd": "CGL", "LimitAmt": "1,000,000.00",
         "DeductAmt": "1,000.00", "EffDt": "20260401", "ExpDt": "20270401"},
        {"PolicyNumber": "C-5500", "InsuredName": "Sunrise Cafe", "CoverageCd": "BPP", "LimitAmt": "250,000.00",
         "DeductAmt": "1,000.00", "EffDt": "20260401", "ExpDt": "20270401"},
        {"PolicyNumber": "C-5501", "InsuredName": "Old Mill Books", "CoverageCd": "XYZ9", "LimitAmt": "750,000.00",
         "DeductAmt": "500.00", "EffDt": "20260515", "ExpDt": "20270515"},
    ],
}

# Effective-dated reference data: (source code, canonical, valid_from, valid_to, version)
REFERENCE: list[tuple[str, str, str, str | None, int]] = [
    ("GL", "GENERAL_LIABILITY", "2000-01-01", None, 1),
    ("CGL", "GENERAL_LIABILITY", "2000-01-01", None, 1),
    ("PROP", "COMMERCIAL_PROPERTY", "2000-01-01", None, 1),
    ("BPP", "COMMERCIAL_PROPERTY", "2000-01-01", "2026-05-01", 1),
    ("BPP", "BUSINESS_PERSONAL_PROPERTY", "2026-05-01", None, 2),
    ("WC", "WORKERS_COMP", "2000-01-01", None, 1),
    ("COMM_AUTO", "COMMERCIAL_AUTO", "2000-01-01", None, 1),
    ("PROF_LIAB", "PROFESSIONAL_LIABILITY", "2000-01-01", None, 1),
]

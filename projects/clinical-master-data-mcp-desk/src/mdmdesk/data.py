"""Invented records, as three source systems might hold them."""

SOURCE_RECORDS = [
    # id, system, name, tax_id, city, bank_account, spend_usd
    ("ERP-1001", "Finance ERP", "Northlake Bioanalytics LLC", "84-1029931", "Durham", "****4410", 412000),
    ("PRC-2207", "Procurement", "North Lake Bioanalytics", "84-1029931", "Durham", "****4410", 96500),
    ("CTM-0031", "Trial management", "Northlake Bio-analytics", "84-1029931", "Durham", "", 0),
    ("ERP-1002", "Finance ERP", "Cedar Ridge Clinical Research", "61-7745102", "Tulsa", "****0938", 655000),
    ("CTM-0044", "Trial management", "Cedar Ridge Clinical Research Inc.", "61-7745102", "Tulsa", "", 0),
    ("ERP-1003", "Finance ERP", "Harbor Point Cold Chain", "33-5590284", "Newark", "****7715", 188400),
    ("PRC-2231", "Procurement", "Harbour Point Coldchain", "33-5590284", "Newark", "****7715", 57200),
    ("ERP-1004", "Finance ERP", "Summit Rheumatology Associates", "47-2201876", "Boise", "****5522", 240000),
    ("PRC-2290", "Procurement", "Summit Rheumatology Associates", "92-0034415", "Reno", "****8861", 73000),
]

SITES = [
    ("Site 101", "Cedar Ridge Clinical Research", "Active", 14),
    ("Site 102", "Summit Rheumatology Associates", "Active", 9),
    ("Site 103", "Lakeshore Neurology Group", "Start-up", 0),
]

PEOPLE = {
    "clin": ("Priya, clinical operations analyst", "grp-clinical-ops"),
    "fin": ("Marcus, finance analyst", "grp-finance"),
    "help": ("Dana, IT service desk", "grp-service-desk"),
}

GROUPS = {"grp-clinical-ops": "Clinical operations", "grp-finance": "Finance", "grp-service-desk": "IT service desk"}

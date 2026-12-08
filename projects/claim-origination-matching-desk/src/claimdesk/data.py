"""Synthetic fixtures: law summaries, incident notices (with hand-written gold), people, open claims.

Every company, person and amount here is invented.
"""

from __future__ import annotations

AS_OF = "2026-12-01"

AUTHORITIES = {
    "A1": "State breach-notification law: residents must be notified within 60 days of discovery; "
          "private right of action where unencrypted personal data was exposed.",
    "A2": "Consumer privacy act: statutory damages of $100 to $750 per consumer per incident "
          "when unencrypted personal information is exposed.",
    "A3": "Interception statute: statutory damages of $250 per consumer where communications "
          "are shared with a third party without consent.",
    "A4": "Antitrust law: purchasers may recover the overcharge from a price-fixing agreement, "
          "including indirect purchasers under state law.",
    "A5": "Arbitration: a conspicuous mandatory-arbitration clause with a class waiver is "
          "generally enforceable and weakens a class case.",
    "A6": "Limitation: claims lapse three years after discovery.",
    "A7": "Standing: exposure of low-sensitivity data (name, email, address, IP only) is "
          "generally not a concrete harm.",
}

# gold: refer | needs_info | decline  (hand-labelled by a reviewer's reading, not by the rules)
NOTICES = [
    {"id": "N-01", "gold": "refer", "text":
     "Notice of Data Incident, Northwind Fitness. On 2026-06-14 we discovered that an unauthorized "
     "party accessed our customer database. About 48,000 customers in CA, NY and TX are affected. "
     "Exposed: full name, social security number and health metrics. The data was stored "
     "unencrypted."},
    {"id": "N-02", "gold": "decline", "text":
     "Maple Mail security update. On 2026-08-02 an unauthorized party accessed a subscriber list. "
     "22,000 subscribers in OH and PA are affected. Exposed: email address only."},
    {"id": "N-03", "gold": "decline", "text":
     "Notice of Data Incident, Brightpath Lending. On 2021-02-10 an unauthorized party accessed "
     "loan files of 90,000 customers in FL and GA. Exposed: social security number, bank account "
     "number. Stored unencrypted."},
    {"id": "N-04", "gold": "refer", "text":
     "Hopper Rides data incident. On 2026-09-20 a breach of our rider database was discovered. "
     "210,000 users in CA, NY, TX and FL are affected. Exposed: name, payment card number, home "
     "address. Stored in plaintext."},
    {"id": "N-05", "gold": "needs_info", "text":
     "Quillbox Storage reported that an unauthorized party accessed some customer files on "
     "2026-10-05. Exposed: social security number. The data was stored unencrypted. The number "
     "of affected people has not been disclosed."},
    {"id": "N-06", "gold": "needs_info", "text":
     "Crestline Clinics notice. On 2026-07-11 an unauthorized party accessed an archive holding "
     "30,000 patients in WA and OR. Exposed: social security number, health records. The archive "
     "was encrypted."},
    {"id": "N-07", "gold": "refer", "text":
     "CareLink Telehealth tracking report. Our site shared appointment pages and health intake "
     "answers of 15,000 patients in CA, IL and NJ with an advertising platform through a tracking "
     "pixel, without consent, from 2023 to 2026-05-30."},
    {"id": "N-08", "gold": "decline", "text":
     "Pantry Recipes tracking disclosure. A tracking pixel shared page-view counts of 8,000 "
     "readers with an analytics vendor. Readers accepted the consent banner. Discovered "
     "2026-04-18."},
    {"id": "N-09", "gold": "refer", "text":
     "SkyLine Air fee litigation summary. Competitors agreed to raise checked-bag fees; analysis "
     "shows a 6% overcharge affecting 400,000 purchasers, average annual spend of $240. "
     "Discovered 2026-03-09."},
    {"id": "N-10", "gold": "needs_info", "text":
     "Reports that three regional ice suppliers agreed on prices in 2026-02. Competitors "
     "coordinated; the size of the overcharge and the number of purchasers are unknown."},
    {"id": "N-11", "gold": "needs_info", "text":
     "Small-town cable agreement. Two providers agreed on prices, a 1% overcharge affecting 3,000 "
     "purchasers, average annual spend of $600. Discovered 2026-05-02."},
    {"id": "N-12", "gold": "refer", "text":
     "Session-replay disclosure, Harbor Savings Bank. On 2026-01-22 we found that recordings of "
     "60,000 customers in MA and CT on the login page, including bank account numbers, were "
     "shared with a third-party vendor without consent. Our terms require mandatory arbitration."},
    {"id": "N-13", "gold": "decline", "text":
     "Service update: we are changing our terms of service and our logo. Discovered 2026-11-01."},
    {"id": "N-14", "gold": "needs_info", "text":
     "Garden Tools Co. breach. On 2026-05-05 an unauthorized party accessed 700 customers in OR. "
     "Exposed: social security number. Stored unencrypted."},
    {"id": "N-15", "gold": "refer", "text":
     "Veritas Pay incident. On 2026-04-27 a breach exposed 75,000 users in NY, NJ and CT. Exposed: "
     "social security number, bank account number. The data was encrypted, but the encryption keys "
     "were also taken in the same breach."},
    {"id": "N-17", "gold": "refer", "text":
     "Delta Health Plans notice. On 2026-08-30 an unauthorized party accessed records of about "
     "forty thousand members in IL. Exposed: social security number, medical records. Stored "
     "unencrypted."},
    {"id": "N-16", "gold": "refer", "text":
     "Lumen Genetics notice. On 2026-02-14 an unauthorized party accessed 120,000 customers in CA, "
     "WA, TX and NY. Exposed: health records, full name. Stored unencrypted. Our terms require "
     "mandatory arbitration."},
]

CLAIMS = [
    {"id": "CL-1", "name": "Fitness-app data incident settlement", "source": "purchase_emails",
     "deadline": "2027-01-15", "rule": "Receipt from Northwind Fitness dated 2023-01-01 to 2026-06-14",
     "payout": "$60 flat"},
    {"id": "CL-2", "name": "Rideshare data incident settlement", "source": "account_list",
     "deadline": "2027-03-01", "rule": "Hopper Rides account in CA, NY, TX or FL",
     "payout": "$45 flat"},
    {"id": "CL-3", "name": "Airline bag-fee antitrust settlement", "source": "travel_receipts",
     "deadline": "2027-02-01", "rule": "SkyLine Air tickets dated 2019-01-01 to 2022-12-31",
     "payout": "1.5% of fares, capped at $90"},
    {"id": "CL-4", "name": "Telehealth tracking settlement", "source": "browser_history",
     "deadline": "2027-02-20", "rule": "Visit to CareLink Telehealth dated 2021-01-01 to 2026-05-30",
     "payout": "$120 flat"},
    {"id": "CL-5", "name": "Streaming tracking settlement", "source": "purchase_emails",
     "deadline": "2026-10-30", "rule": "Receipt from StreamBox dated 2020-01-01 to 2025-12-31",
     "payout": "$35 flat"},
]

SOURCE_LABELS = {
    "purchase_emails": "Purchase receipts (email)",
    "account_list": "Online account list",
    "travel_receipts": "Travel receipts",
    "browser_history": "Browser history export",
}

PEOPLE = {
    "P-1": {"name": "Avery (synthetic)", "default_consent": ["purchase_emails", "account_list",
                                                              "travel_receipts"],
            "sources": {
                "purchase_emails": [
                    {"id": "e1", "vendor": "Northwind Fitness", "date": "2024-03-02", "cents": 1999},
                    {"id": "e2", "vendor": "StreamBox", "date": "2022-07-14", "cents": 1299}],
                "account_list": [{"id": "a1", "service": "Hopper Rides", "state": "CA"}],
                "travel_receipts": [
                    {"id": "t1", "carrier": "SkyLine Air", "date": "2021-05-10", "cents": 18000},
                    {"id": "t2", "carrier": "SkyLine Air", "date": "2022-11-02", "cents": 24000}],
                "browser_history": [
                    {"id": "b1", "vendor": "CareLink Telehealth", "date": "2025-02-11"}]}},
    "P-2": {"name": "Blake (synthetic)", "default_consent": ["account_list", "browser_history"],
            "sources": {
                "purchase_emails": [{"id": "e1", "vendor": "Garden Tools Co", "date": "2025-04-01",
                                     "cents": 4500}],
                "account_list": [{"id": "a1", "service": "Hopper Rides", "state": "OR"},
                                 {"id": "a2", "service": "Quillbox Storage", "state": "OR"}],
                "travel_receipts": [{"id": "t1", "carrier": "SkyLine Air", "date": "2020-08-19",
                                     "cents": 41000}],
                "browser_history": [
                    {"id": "b1", "vendor": "CareLink Telehealth", "date": "2023-09-30"},
                    {"id": "b2", "vendor": "Pantry Recipes", "date": "2026-04-18"}]}},
    "P-3": {"name": "Casey (synthetic)", "default_consent": ["purchase_emails", "account_list",
                                                              "travel_receipts", "browser_history"],
            "sources": {
                "purchase_emails": [{"id": "e1", "vendor": "StreamBox", "date": "2021-01-05",
                                     "cents": 1599}],
                "account_list": [{"id": "a1", "service": "Hopper Rides", "state": "NY"}],
                "travel_receipts": [{"id": "t1", "carrier": "SkyLine Air", "date": "2023-06-01",
                                     "cents": 52000}],
                "browser_history": []}},
    "P-4": {"name": "Devon (synthetic)", "default_consent": ["purchase_emails"],
            "sources": {
                "purchase_emails": [{"id": "e1", "vendor": "Northwind Fitness", "date": "2026-07-01",
                                     "cents": 1999}],
                "account_list": [{"id": "a1", "service": "Hopper Rides", "state": "TX"}],
                "travel_receipts": [{"id": "t1", "carrier": "SkyLine Air", "date": "2018-12-20",
                                     "cents": 9000}],
                "browser_history": [{"id": "b1", "vendor": "CareLink Telehealth",
                                     "date": "2026-06-15"}]}},
}

# Hand-labelled expectation with every source consented: (person, claim) -> status.
MATCH_GOLD = {
    ("P-1", "CL-1"): "eligible", ("P-1", "CL-2"): "eligible", ("P-1", "CL-3"): "eligible",
    ("P-1", "CL-4"): "eligible", ("P-1", "CL-5"): "expired",
    ("P-2", "CL-1"): "not_eligible", ("P-2", "CL-2"): "not_eligible",
    ("P-2", "CL-3"): "eligible", ("P-2", "CL-4"): "eligible", ("P-2", "CL-5"): "not_eligible",
    ("P-3", "CL-1"): "not_eligible", ("P-3", "CL-2"): "eligible", ("P-3", "CL-3"): "not_eligible",
    ("P-3", "CL-4"): "not_eligible", ("P-3", "CL-5"): "expired",
    ("P-4", "CL-1"): "not_eligible", ("P-4", "CL-2"): "eligible", ("P-4", "CL-3"): "not_eligible",
    ("P-4", "CL-4"): "not_eligible", ("P-4", "CL-5"): "not_eligible",
}

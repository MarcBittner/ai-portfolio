"""Synthetic submissions, quotes and carrier guidelines. Every business, person and carrier here is fictional."""

SUBMISSIONS = {
    "bakery": {
        "title": "Messy broker email + application form (they disagree)",
        "text": """From: Dana (producer)
Subject: new biz - Harbor Lane Bakery, need quotes by Friday

hey team, forwarding Harbor Lane Bakery LLC. They're a wholesale + retail bakery in Tacoma, WA.
Owner says sales were about $4.2M last year. 38 employees. Want GL at $1M per occurrence / $2M aggregate.
Current carrier non-renewing, effective date needed 01/15/2027. They had one slip and fall claim in 2025, paid $12,500.

--- attached application (ACORD-style) ---
APPLICANT NAME: Harbor Lane Bakery LLC
STATE: WA
NATURE OF BUSINESS: Wholesale and retail bakery
ANNUAL GROSS SALES: $3,850,000
NUMBER OF EMPLOYEES: 38
PROPOSED EFFECTIVE DATE: 01/15/2027
""",
    },
    "roofer": {
        "title": "Contractor with a loss history (appetite problem)",
        "text": """From: Luis
Subject: Summit Ridge Roofing - GL

Summit Ridge Roofing Inc, commercial roofing contractor based in Austin, TX. Revenue $6.8M, 52 employees.
Looking for $2M per occurrence, $4M aggregate. Effective 03/01/2027.
Loss runs: 3 claims in the last 3 years, total incurred $214,000. About 30% of work is above three stories.
""",
    },
    "clinic": {
        "title": "Thin email (most fields missing, the desk must not guess)",
        "text": """From: Mara
Subject: quick one

Can you get me something for Bright Paws Veterinary Clinic? They're in Oregon. Need it soon, the lease requires liability.
""",
    },
}

GOLD = {
    "bakery": {"insured_name": "Harbor Lane Bakery LLC", "state": "WA", "employees": 38, "occurrence_limit": 1_000_000,
               "aggregate_limit": 2_000_000, "effective_date": "2027-01-15", "revenue": "CONFLICT", "loss_count": 1, "loss_incurred": 12_500},
    "roofer": {"insured_name": "Summit Ridge Roofing Inc", "state": "TX", "revenue": 6_800_000, "employees": 52, "occurrence_limit": 2_000_000,
               "aggregate_limit": 4_000_000, "effective_date": "2027-03-01", "loss_count": 3, "loss_incurred": 214_000},
    "clinic": {"insured_name": "Bright Paws Veterinary Clinic", "state": "OR"},
}

# Eval-only documents, phrased differently from the guided samples so the offline rules can miss.
HOLDOUT = {
    "florist": ("Applicant: Wildstem Floral LLC. Located in Boise, ID. Gross sales $910K. 7 employees. $1M occurrence / $2M aggregate. Effective date 2027-02-01.",
                {"insured_name": "Wildstem Floral LLC", "state": "ID", "revenue": 910_000, "employees": 7, "occurrence_limit": 1_000_000,
                 "aggregate_limit": 2_000_000, "effective_date": "2027-02-01"}),
    "machine": ("new sub for Ironclad Machine Works Inc out of Dayton, OH. they do about four and a half million in sales with a crew of 24. "
                "no losses in five years. want it to start April 1st 2027.",
                {"insured_name": "Ironclad Machine Works Inc", "state": "OH", "revenue": 4_500_000, "employees": 24, "effective_date": "2027-04-01", "loss_count": 0}),
    "daycare": ("APPLICANT NAME: Little Orchard Learning Center\nSTATE: CO\nANNUAL GROSS SALES: $1,200,000\n"
                "NUMBER OF EMPLOYEES: 19\nPROPOSED EFFECTIVE DATE: 05/10/2027\n",
                {"insured_name": "Little Orchard Learning Center", "state": "CO", "revenue": 1_200_000, "employees": 19, "effective_date": "2027-05-10"}),
}

REQUIREMENT = {"occurrence_limit": 1_000_000, "aggregate_limit": 2_000_000, "max_deductible": 5_000,
               "must_cover": ["products-completed operations", "additional insured", "assault and battery"]}

QUOTES = {
    "Northgate Mutual": """Premium: $18,400
Each occurrence limit: $1,000,000
General aggregate: $2,000,000
Deductible: $2,500
Includes: products-completed operations, additional insured, assault and battery
Exclusions: communicable disease, cyber liability""",
    "Cedar Specialty": """Premium: $14,950
Each occurrence limit: $1,000,000
General aggregate: $2,000,000
Deductible: $5,000
Includes: additional insured, assault and battery
Exclusions: products-completed operations, communicable disease""",
    "Atlas Surplus Lines": """Premium: $16,200
Each occurrence limit: $1,000,000
General aggregate: $1,000,000
Deductible: $10,000
Includes: products-completed operations, additional insured, assault and battery
Exclusions: cyber liability""",
}

GUIDELINES = [
    {"carrier": "Northgate Mutual", "id": "NM-1", "states": ["WA", "OR", "ID", "CA", "CO"], "max_revenue": 10_000_000, "max_losses": 2,
     "text": "Preferred market for food manufacturing, bakeries, restaurants, florists and retail shops in western states. Up to 2 losses in three years."},
    {"carrier": "Cedar Specialty", "id": "CS-4", "states": ["WA", "TX", "OR", "OH", "AZ"], "max_revenue": 25_000_000, "max_losses": 4,
     "text": "Writes contractors including roofing, framing and concrete, plus machine shops and light manufacturing. Roofing above three stories needs a supplemental."},
    {"carrier": "Atlas Surplus Lines", "id": "AT-2", "states": ["TX", "FL", "LA", "OK", "WA", "OR", "OH"], "max_revenue": 50_000_000, "max_losses": 6,
     "text": "Surplus lines market for hard-to-place risks: roofing contractors with loss history, bars, demolition and hazardous contracting."},
    {"carrier": "Harbor Care Underwriters", "id": "HC-7", "states": ["OR", "WA", "CO", "ID"], "max_revenue": 8_000_000, "max_losses": 1,
     "text": "Healthcare and care services: veterinary clinics, dental offices, daycare and learning centers. Professional and general liability."},
]

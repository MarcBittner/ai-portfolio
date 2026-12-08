"""Synthetic deal bundles. All parties, places and figures are invented.

Each document is {id, file, title, date, pages}; a page is {"text": ...} or a
scanned grid from ``ocr.make_scan``. ``KEY`` is the labelled answer key the eval
scores against (value None = the bundle does not contain the term).
"""

from dmemo.ocr import make_scan

LEASE_P1 = """GROUND LEASE AGREEMENT

This Ground Lease (the "Lease") is made on March 1, 2021 between Harlan Ridge Farms LLC ("Landowner") and Sunfield Solar 2 LLC ("Tenant") for approximately 640 acres in Kern Valley County (the "Premises").

1. Premises. Landowner leases the Premises to Tenant for the construction and operation of a solar generating facility, including access roads, collection lines and an operations building.

2. Term. The Term of this Lease shall be 35 years from the Effective Date, with two renewal options of five years each.

3. Rent. Tenant shall pay ground rent of $850 per acre per year, payable annually in advance on the first day of each lease year."""

LEASE_P2 = """4. Construction Period. Tenant may enter the Premises to survey and construct from the Effective Date. Crop damage during construction shall be compensated at the county average yield price.

9. Insurance. Tenant shall maintain commercial general liability insurance of not less than $5,000,000 per occurrence and shall name Landowner as an additional insured.

12. Assignment. Tenant may not assign this Lease without Landowner's prior written consent, which shall not be unreasonably withheld, conditioned or delayed. Assignment to a lender or affiliate for financing purposes requires notice only."""

LEASE_P3 = """13. Decommissioning. Tenant shall remove all above-ground improvements within twelve months after the end of the Term.

14. Default and Termination. 14.1 Landowner may terminate this Lease if Tenant fails to cure a default within 90 days after written notice from Landowner. 14.2 Termination shall not release Tenant from obligations accrued before the termination date.

15. Notices. Notices shall be in writing and delivered to the addresses stated on the signature page.

Signed by the authorized representatives of Landowner and Tenant as of the date first written above."""

AMEND1 = """FIRST AMENDMENT TO GROUND LEASE

This First Amendment is made on June 15, 2022 between Harlan Ridge Farms LLC and Sunfield Solar 2 LLC and amends the Ground Lease dated March 1, 2021.

A. Section 2 is amended so that the Term of this Lease shall be 40 years from the Effective Date.

B. Section 3 is amended so that ground rent is $925 per acre per year, beginning with the next lease year.

C. Except as amended here, the Lease remains in full force."""

AMEND2_P1 = """SECOND AMENDMENT TO GROUND LEASE

This Second Amendment is made on November 20, 2023 between Harlan Ridge Farms LLC and Sunfield Solar 2 LLC. It amends the Ground Lease dated March 1, 2021, as already amended by the First Amendment dated June 15, 2022.

A. Section 2 is further amended so that the Term of this Lease shall be 4? years from the Effective Date.

B. Section 3 is further amended so that ground rent is $1,010 per acre per year, beginning with the lease year after the Commercial Operation Date."""

AMEND2_P2 = """C. Section 14.1 is replaced in its entirety by the following: Landowner may terminate this Lease only for non-payment of rent that continues for more than 120 days after written notice from Landowner to Tenant and to each lender of record.

D. Except as amended here and in the First Amendment, the Lease remains in full force and effect.

Signed by the authorized representatives of Landowner and Tenant."""

IA = [
    """INTERCONNECTION AGREEMENT

This Interconnection Agreement is made on September 1, 2022 among Sunfield Solar 2 LLC ("Interconnection Customer"), Valley Grid Transmission Co. ("Transmission Provider") and Valley Grid Operations ("Operator").

1. Facility. The Generating Facility has a maximum capacity of 120 MW (AC) at the Point of Interconnection, a 230 kV substation owned by the Transmission Provider.

2. Scope. The Transmission Provider shall design, procure and construct the Interconnection Facilities and Network Upgrades described in Appendix A.""",
    """3. Security. The Interconnection Customer shall post security of $2,400,000 for Network Upgrades within 30 days after the effective date of this Agreement, in the form of a letter of credit or cash.

4. Study Costs. Study costs incurred before the effective date are not reimbursable.""",
    """5. Commercial Operation. Commercial Operation must be achieved on or before December 31, 2028. If it is not, the Transmission Provider may terminate this Agreement after 60 days written notice.

6. Dispute Resolution. Disputes shall be referred first to senior management and then to arbitration.""",
]

PPA = [
    """POWER PURCHASE AGREEMENT

This Power Purchase Agreement is made on October 12, 2022 between Sunfield Solar 2 LLC ("Seller") and Coastal Utility Cooperative ("Buyer").

1. Price. Buyer shall pay a Contract Price of $38.50 per MWh for all Delivered Energy, escalating 2 percent on each anniversary of the Commercial Operation Date.""",
    """2. Delivery Term. The Delivery Term is 20 years from the Commercial Operation Date.

3. Environmental Attributes. All renewable energy credits generated by the Facility transfer to Buyer at no additional charge.""",
    """4. Curtailment. Curtailment is addressed in Exhibit C.

5. Credit Support. Seller shall provide development security as described in Exhibit D.

6. Governing Law. This Agreement is governed by the laws of the State of California.""",
]

CUP = [
    """CONDITIONAL USE PERMIT 2022-017

The Kern Valley County Planning Commission approved this Conditional Use Permit on April 2, 2022 for a 120 MW solar generating facility on 640 acres.

Condition 1. This permit shall expire unless construction commences within 24 months of the date of approval.""",
    """Condition 7. Applicant shall file a decommissioning plan with the County prior to the issuance of building permits.

Condition 9. Applicant shall maintain a 50 foot setback from all public roads.""",
]

TITLE = [
    """TITLE COMMITMENT

Commitment date: January 10, 2023. Proposed insured: Sunfield Solar 2 LLC.

Schedule A. Fee owner of record: Harlan Ridge Farms LLC. Owner contact on file: ssn 412-55-9087, phone (555) 013-4477, email landowner.contact@example.com. Account no. 4471029983.""",
    """Schedule B-II. Exceptions to coverage:

1. Deed of Trust securing $4,000,000 in favor of Prairie Credit Bank, recorded in Book 388.

2. Pipeline easement 30 feet in width recorded in Book 412.""",
]

EMAIL = """From: landowner.contact@example.com
Subject: documents for the project

Attached are the lease papers. We talked about ground rent of around $900 per acre per year during negotiations, but please use whatever the signed amendments say. Phone (555) 013-4477 if anything is unclear."""


def _p(t: str) -> dict:
    return {"text": t}


def bundle_demo() -> list[dict]:
    return [
        {"id": "D1", "file": "01_ground_lease.pdf", "title": "Ground Lease Agreement", "date": "2021-03-01",
         "pages": [_p(LEASE_P1), _p(LEASE_P2), _p(LEASE_P3)]},
        {"id": "D2", "file": "02_first_amendment.pdf", "title": "First Amendment to Ground Lease",
         "date": "2022-06-15", "pages": [_p(AMEND1)]},
        {"id": "D3", "file": "03_second_amendment_SCAN.pdf", "title": "Second Amendment to Ground Lease",
         "date": "2023-11-20", "pages": [make_scan(AMEND2_P1, 1), make_scan(AMEND2_P2, 1)]},
        {"id": "D4", "file": "04_interconnection_agreement.pdf", "title": "Interconnection Agreement",
         "date": "2022-09-01", "pages": [_p(t) for t in IA]},
        {"id": "D5", "file": "05_power_purchase_agreement.pdf", "title": "Power Purchase Agreement",
         "date": "2022-10-12", "pages": [_p(t) for t in PPA]},
        {"id": "D6", "file": "06_conditional_use_permit.pdf", "title": "Conditional Use Permit 2022-017",
         "date": "2022-04-02", "pages": [_p(t) for t in CUP]},
        {"id": "D7", "file": "07_title_commitment.pdf", "title": "Title Commitment",
         "date": "2023-01-10", "pages": [_p(t) for t in TITLE]},
        {"id": "D8", "file": "08_landowner_email.eml", "title": "Email: documents for the project",
         "date": "2023-12-01", "pages": [_p(EMAIL)]},
    ]


def bundle_other() -> list[dict]:
    return [{"id": "X1", "file": "x1_ground_lease.pdf", "title": "Ground Lease Agreement", "date": "2020-01-01",
             "pages": [_p("GROUND LEASE AGREEMENT\n\nProject Nightjar. Tenant shall pay ground rent of $1 per acre per year. "
                          "The Term of this Lease shall be 99 years from the Effective Date.")]}]


BUNDLES = {"demo-fund": bundle_demo, "other-fund": bundle_other}
DEFAULT_TENANT = "demo-fund"

KEY = {
    "ground_rent": {"value": "$1,010", "doc": "D3", "page": 1},
    "lease_term": {"value": "45 years", "doc": "D3", "page": 1, "unreadable": True},
    "landowner_termination": {"value": "120 days", "doc": "D3", "page": 2},
    "premises_acres": {"value": "640 acres", "doc": "D1", "page": 1},
    "assignment_consent": {"value": "prior written consent", "doc": "D1", "page": 2},
    "purchase_option": {"value": None},
    "ic_capacity": {"value": "120 MW", "doc": "D4", "page": 1},
    "ic_security": {"value": "$2,400,000", "doc": "D4", "page": 2},
    "ic_cod_deadline": {"value": "December 31, 2028", "doc": "D4", "page": 3},
    "ic_withdrawal_penalty": {"value": None},
    "ppa_price": {"value": "$38.50/MWh", "doc": "D5", "page": 1},
    "ppa_term": {"value": "20 years", "doc": "D5", "page": 2},
    "ppa_curtailment_cap": {"value": None},
    "permit_commence": {"value": "24 months", "doc": "D6", "page": 1},
    "decommissioning_bond": {"value": None},
    "lien_amount": {"value": "$4,000,000", "doc": "D7", "page": 2},
    "easement_width": {"value": "30 feet", "doc": "D7", "page": 2},
}

GUIDED_QUESTIONS = [
    "What is the current ground rent per acre?",
    "How many MW is the interconnection capacity?",
    "What is the PPA price per MWh?",
    "What is the decommissioning bond amount?",
    "Does the tenant have an option to purchase the land?",
]

"""Made-up documents for a made-up solar project, and the drafts a model might write about them."""

# Each line: (page, text, ocr confidence).
DOCS = {
    "lease": {"title": "Ground lease (scanned)", "lines": [
        (1, "This Ground Lease is dated March 3, 2025 between Harlan Mesa Farms (Owner) and Juniper Flat Solar LLC (Tenant).", 0.97),
        (1, "The Premises are 412 acres of dry pasture described in Exhibit A.", 0.96),
        (2, "The Development Term is thirty-six (36) months from March 3, 2025.", 0.95),
        (2, "Tenant may end this Lease during the Development Term on sixty (60) days written notice.", 0.94),
        (3, "Annual rent in the Operating Term is $950 per acre, rising 2.5% each year after the first.", 0.93),
        (4, "Owner consent is required for any assignment other than to a lender or an affiliate.", 0.92),
        (5, "Before construction Tenant shall post decommissioning security of $185,000.", 0.58),
    ]},
    "permit": {"title": "County use permit (scanned)", "lines": [
        (1, "Conditional Use Permit CUP-25-014, approved June 10, 2025 by the Calder County Board.", 0.96),
        (1, "Construction must begin within twenty-four (24) months of June 10, 2025.", 0.95),
        (2, "Panels and equipment shall be set back at least 150 feet from any residential property line.", 0.97),
        (2, "Nameplate capacity shall not exceed 80 MWac.", 0.95),
        (3, "A decommissioning bond of $240,000 shall be posted before any building permit.", 0.91),
    ]},
    "drawing": {"title": "Site plan notes (engineering sheet)", "lines": [
        (1, "Array capacity: 86 MWac, 108 MWdc.", 0.88),
        (1, "Nearest residence setback: 120 feet, north boundary.", 0.86),
        (1, "Inverter pads: 22. Access road width: 20 feet.", 0.84),
    ]},
}


def _c(doc, quote):
    return {"doc": doc, "quote": quote}


# "drafts" are tried in order: a second draft is what the model returns after the checker says why the first failed.
FINDINGS = [
    {"id": "dev-end", "question": "When does the Development Term end?", "drafts": [
        {"claim": "The Development Term ends on March 3, 2027.", "value": "March 3, 2027", "rule": "add_months",
         "cites": [_c("lease", "thirty-six (36) months from March 3, 2025")]},
        {"claim": "The Development Term ends on March 3, 2028.", "value": "March 3, 2028", "rule": "add_months",
         "cites": [_c("lease", "thirty-six (36) months from March 3, 2025")]}]},
    {"id": "build-by", "question": "By what date must construction begin?", "drafts": [
        {"claim": "Construction must begin by June 10, 2027.", "value": "June 10, 2027", "rule": "add_months",
         "cites": [_c("permit", "within twenty-four (24) months of June 10, 2025")]}]},
    {"id": "rent-5", "question": "What is the rent in operating year 5?", "drafts": [
        {"claim": "Rent in operating year 5 is $432,032.", "value": "$432,032", "rule": "rent_year", "year": 5,
         "cites": [_c("lease", "412 acres"), _c("lease", "$950 per acre, rising 2.5% each year")]}]},
    {"id": "setback", "question": "Does the layout meet the residential setback?", "drafts": [
        {"claim": "The layout meets the residential setback.", "value": "meets", "rule": "at_least", "unit": "feet",
         "cites": [_c("drawing", "Nearest residence setback:"), _c("permit", "from any residential property line")]},
        {"claim": "The layout does not meet the residential setback.", "value": "fails", "rule": "at_least", "unit": "feet",
         "cites": [_c("drawing", "Nearest residence setback:"), _c("permit", "from any residential property line")]}]},
    {"id": "capacity", "question": "Is the designed capacity within the permit?", "drafts": [
        {"claim": "The designed capacity is within the permit limit.", "value": "meets", "rule": "at_most", "unit": "MWac",
         "cites": [_c("drawing", "Array capacity:"), _c("permit", "Nameplate capacity shall not exceed")]},
        {"claim": "The designed capacity is over the permit limit.", "value": "exceeds", "rule": "at_most", "unit": "MWac",
         "cites": [_c("drawing", "Array capacity:"), _c("permit", "Nameplate capacity shall not exceed")]}]},
    {"id": "notice", "question": "How much notice ends the lease during development?", "drafts": [
        {"claim": "Tenant may end the lease on 30 days notice.", "value": "30", "rule": "quoted",
         "cites": [_c("lease", "on thirty (30) days written notice")]},
        {"claim": "Tenant may end the lease on 60 days notice.", "value": "60", "rule": "quoted",
         "cites": [_c("lease", "on sixty (60) days written notice")]}]},
    {"id": "bond", "question": "What decommissioning security is required?", "drafts": [
        {"claim": "Decommissioning security is $185,000.", "value": "$185,000", "rule": "quoted", "topic": "decommissioning",
         "cites": [_c("lease", "decommissioning security of $185,000")]}]},
    {"id": "curtail", "question": "Is there a cap on curtailment?", "drafts": [
        {"claim": "Curtailment is capped at 5% a year.", "value": "5%", "rule": "quoted",
         "cites": [_c("lease", "curtailment shall not exceed 5% in any year")]}]},
]

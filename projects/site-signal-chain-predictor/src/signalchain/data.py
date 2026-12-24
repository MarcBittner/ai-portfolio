"""Invented places and records. Batch n of a site is what arrived by the date WEEKS[n]."""

WEEKS = ["2026-03-02", "2026-03-09", "2026-03-16"]

AGENT = "Agent at 90 Ferry Road, suite 2"
OTHER_AGENT = "Agent at 5 Depot Road"
FILING_SERVICE = "Agent at 12 Mill Road"
# How many companies the invented company register lists under each agent.
AGENT_COMPANIES = {AGENT: 3, OTHER_AGENT: 2, FILING_SERVICE: 2400}


def r(rid, when, source, place, kind, detail, agent=None):
    return {"id": rid, "date": when, "source": source, "place": place, "kind": kind, "detail": detail, "agent": agent}


def lots(numbers, street, extra=None):
    names = {n: [f"{n} {street}"] for n in numbers}
    for n, alias in (extra or {}).items():
        names[n].append(alias)
    return names


SITES = {
    "quarry": {
        "name": "Quarry Street, lots 14, 16 and 18",
        "address": "14 Quarry Street",
        "kind": "Three houses that could become one apartment building",
        "parcels": lots(["14", "16", "18"], "Quarry Street", {"14": "Parcel 0412-014"}),
        "batches": [
            [
                r("R1", "2025-07-08", "Court docket", "14 Quarry Street", "life_event",
                  "Family court filing to end a marriage, parties withheld"),
                r("R2", "2025-07-15", "Legal notices bulletin", "14 Quarry St.", "life_event",
                  "Notice of the same family court filing"),
                r("R3", "2025-10-02", "Broker listing", "14 QUARRY ST", "listing", "House listed, large lot"),
                r("R4", "2025-10-04", "Listing website", "Parcel 0412-014", "listing", "Copy of a broker listing"),
                r("R5", "2026-01-12", "County deed", "Parcel 0412-014", "company_sale",
                  "Bought by Holding LLC 14Q", AGENT),
                r("R6", "2025-11-20", "County deed", "16 Quarry Street", "company_sale",
                  "Bought by Holding LLC 16B", AGENT),
                r("R7", "2024-05-03", "Survey register", "18 Quarry St", "site_survey", "Boundary survey"),
                r("R8", "2026-02-02", "Broker listing", "14 Quarry Lane", "listing", "Cottage listed"),
                r("R9", "2026-02-18", "Court docket", "18 Quarry Street", "life_event", "Probate filing"),
            ],
            [
                r("R10", "2026-03-06", "County deed", "16 Quarry Street", "sale_cancelled",
                  "Deed rescinded, buyer withdrew"),
            ],
            [
                r("R11", "2026-03-11", "County deed", "18 Quarry St.", "company_sale",
                  "Bought by Holding LLC 18F", AGENT),
                r("R12", "2026-03-13", "Community board minutes", "14 Quarry Street", None,
                  "A representative for the owner of 14 and 18 asked what a six-storey residential building "
                  "would need on this block."),
            ],
        ],
    },
    "junction": {
        "name": "Junction Road tracts",
        "address": "200 Junction Road",
        "kind": "Farm tracts that could become a data centre",
        "parcels": lots(["200", "240"], "Junction Road", {"200": "Parcel 77-01"}),
        "batches": [
            [
                r("R1", "2025-12-09", "Utility queue", "Parcel 77-01", "power_request", "40 MW connection requested"),
                r("R2", "2025-12-12", "Trade newsletter", "200 Junction Rd", "power_request",
                  "Report of a 40 MW request"),
                r("R3", "2026-01-20", "County deed", "200 Junction Road", "company_sale",
                  "Farm tract bought by Holding LLC J1", OTHER_AGENT),
            ],
            [
                r("R4", "2026-03-05", "County deed", "240 Junction Road", "company_sale",
                  "Next tract bought by Holding LLC J2", OTHER_AGENT),
            ],
        ],
    },
    "harbor": {
        "name": "Harbor Row, 40 and 42",
        "address": "40 Harbor Row",
        "kind": "Old warehouse and the lot beside it, which could become a hotel",
        "parcels": lots(["40", "42"], "Harbor Row"),
        "batches": [
            [
                r("R1", "2025-08-04", "Broker listing", "40 Harbor Row", "listing", "Warehouse listed"),
                r("R2", "2025-10-30", "County deed", "40 Harbor Row", "company_sale",
                  "Bought by Holding LLC H9", FILING_SERVICE),
                r("R3", "2026-01-15", "City meeting agenda", "40 Harbor Row", "preapplication",
                  "Early question about hotel use"),
                r("R4", "2026-02-10", "County deed", "42 Harbor Row", "company_sale",
                  "Bought by Holding LLC K3", FILING_SERVICE),
                r("R5", "2026-02-24", "Landmarks register", "40 Harbor Row", "protected",
                  "Building and interior listed as a landmark"),
            ],
        ],
    },
    "elm": {
        "name": "7 Elm Court",
        "address": "7 Elm Court",
        "kind": "One house that many sources mention",
        "parcels": lots(["7"], "Elm Court"),
        "batches": [
            [
                r("R1", "2026-01-05", "Court docket", "7 Elm Court", "life_event", "Family court filing"),
                r("R2", "2026-01-07", "Legal notices bulletin", "7 Elm Ct", "life_event", "Same filing"),
                r("R3", "2026-01-09", "Local news site", "7 Elm Court", "life_event", "Story about the filing"),
                r("R4", "2026-01-12", "Social post", "7 ELM COURT", "life_event", "Post repeating the story"),
                r("R5", "2026-01-20", "Data broker", "7 Elm Ct.", "life_event", "Record copied from the court"),
            ],
        ],
    },
}

"""Made-up folders with known faults: the shown papers, cured and then broken again in plain and harder ways."""

import random

from . import folder

TUNED_ON = 11
PAGE_SEED = 2027
COUNT = 60

CERTIFICATE = """LANDLORD'S ESTOPPEL CERTIFICATE
Dated December 22, 2026

The Site Lease, as amended, is in full force. No rent is owed and neither party is in default.

Signature page
Landlord: By: /s/ Marla Pruitt, Trustee"""

PERMIT_HOLDER = "Permit holder: Bluecrane Energy Development, LLC."
SIGNED_OUT = "Landlord: By: ______________________\nName:\nTenant: By: ______________________\nName:"
SIGNED_IN = "Landlord: By: /s/ Marla Pruitt\nTenant: By: /s/ Theo Albright"
COMPLETION = "The Guaranteed Substantial Completion Date is August 15, 2027."
EXPLANATION = "is spare capacity for conversion and auxiliary losses to the Point of Interconnection and for early " \
              "degradation"


def _cured():
    f = folder.load(folder.SHOWN)
    f.add("landlord-certificate", CERTIFICATE)
    f.replace("lease-amendment-1", SIGNED_OUT, SIGNED_IN)
    f.replace("county-permit", PERMIT_HOLDER, "Permit holder: Juniper Flats Storage, LLC.")
    f.replace("grid-amendment", "limited to 40 MW", "limited to 50 MW")
    f.replace("construction-contract", "August 15, 2027", "May 14, 2027")
    f.replace("insurance-certificate", "Additional insured: Bluecrane Energy Development, LLC.",
              "Additional insured: Tern Hollow Infrastructure Credit, LP.")
    f.replace("insurance-certificate", "Loss payee: none shown.", "Loss payee: Tern Hollow Infrastructure Credit, LP.")
    f.replace("environmental-report", "July 20, 2026", "December 14, 2026")
    return f


def _drop(kind):
    def break_it(f):
        del f.papers[kind]
        return f"absent:{kind}"

    return break_it


def _swap(key, kind, *pairs):
    def break_it(f):
        for old, new in pairs:
            f.replace(kind, old, new)
        return key

    return break_it


# kind of fault: the ways it is written into a folder. The first of each is the plain one.
FAULTS = {
    "absent": [_drop("landlord-certificate"), _drop("equity-letter")],
    "unsigned": [
        _swap("unsigned:lease-amendment-1", "lease-amendment-1", (SIGNED_IN, SIGNED_OUT)),
        _swap("unsigned:battery-supply", "battery-supply",
              ("Supplier: By: /s/ Anil Raman", "Supplier: By: ______________  Name: Anil Raman")),
        _swap("unsigned:lease-amendment-1", "lease-amendment-1", (SIGNED_IN, "[Signature page to follow]")),
    ],
    "name": [
        _swap("name:county-permit", "county-permit", ("Permit holder: Juniper Flats Storage, LLC.", PERMIT_HOLDER)),
        _swap("name:insurance-certificate", "insurance-certificate",
              ("Named insured: Juniper Flats Storage, LLC.", "Named insured: Juniper Flats Storage II, LLC.")),
        _swap("name:battery-supply", "battery-supply",
              ("Buyer: Juniper Flats Storage, LLC.", "Buyer: Juniper Flats Storage, Inc.")),
    ],
    "grid": [
        _swap("grid:grid-amendment", "grid-amendment", ("limited to 50 MW", "limited to 40 MW")),
        _swap("grid:grid-amendment", "grid-amendment", ("limited to 50 MW", "limited to 40,000 kW")),
        _swap("grid:grid-amendment", "grid-amendment", ("limited to 50 MW", "limited to forty megawatts (40 MW)")),
    ],
    "dates": [
        _swap("dates:construction-contract", "construction-contract", ("May 14, 2027", "August 15, 2027")),
        _swap("dates:construction-contract", "construction-contract", ("May 14, 2027", "8/15/2027")),
        _swap("dates:construction-contract", "construction-contract",
              (COMPLETION.replace("August 15", "May 14"),
               "Substantial Completion is due 540 days after the notice to proceed of April 1, 2027.")),
    ],
    "insurance": [
        _swap("insurance:insurance-certificate", "insurance-certificate",
              ("Additional insured: Tern Hollow Infrastructure Credit, LP.",
               "Additional insured: Bluecrane Energy Development, LLC."),
              ("Loss payee: Tern Hollow Infrastructure Credit, LP.", "Loss payee: none shown.")),
        _swap("insurance:insurance-certificate", "insurance-certificate",
              ("Loss payee: Tern Hollow Infrastructure Credit, LP.", "Loss payee: none shown.")),
    ],
    "stale": [
        _swap("stale:environmental-report", "environmental-report", ("December 14, 2026", "July 20, 2026")),
        _swap("stale:environmental-report", "environmental-report", ("December 14, 2026", "6/30/2026")),
        _swap("stale:environmental-report", "environmental-report",
              ("Report date: December 14, 2026", "Date of report: July 20, 2026")),
    ],
}

# Things that look wrong and are right.
HARMLESS = [
    _swap(None, "environmental-report",
          ("Prepared for Juniper Flats Storage, LLC", "Prepared for JUNIPER FLATS STORAGE, L.L.C.")),
    _swap(None, "grid-agreement", ("Interconnection Service of 50 MW", "Interconnection Service of 50,000 kW")),
    _swap(None, "engineer-report",
          (EXPLANATION, "is a 6 percent overbuild that covers conversion losses and early degradation")),
    _swap(None, "financial-model", ("Construction loan: USD 48.0 million", "Construction loan: $48 MM")),
    _swap(None, "title-commitment", ("18.21 acres", "18.24 acres")),
    _swap(None, "site-lease", ("Tenant: By: /s/ Theo Albright, Manager",
                               "Tenant: By: /s/ Theo Albright, Manager\nWitness (not required): By: ________")),
]


def make(seed=PAGE_SEED, count=COUNT):
    """(folder, keys of the faults written into it)"""
    rng = random.Random(seed)
    made = []
    for _ in range(count):
        f, truth = _cured(), set()
        for variants in FAULTS.values():
            if rng.random() < 0.4:
                # The plain way half the time, so the harder ones do not crowd it out.
                chosen = variants[0] if rng.random() < 0.5 else rng.choice(variants[1:])
                truth.add(chosen(f))
        for harmless in HARMLESS:
            if rng.random() < 0.25:
                harmless(f)
        if rng.random() < 0.5:
            del f.papers["engineer-report-draft"]
        made.append((f, truth))
    return made

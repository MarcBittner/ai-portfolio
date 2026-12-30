"""Three made-up internal processes: four weeks of step history and the items open now."""

import random
from datetime import datetime, timedelta

START = datetime(2026, 11, 2, 8)
WEEKS = 4

# step name, typical hours waiting, typical hours of work, share sent back
FLOWS = {
    "invoices": {
        "team": "Finance",
        "name": "Vendor invoices",
        "item": "invoice",
        "guess": "Approvers sit on them",
        "slow": "Match to purchase order",
        "source": "billing inbox",
        "target": "accounting system",
        "steps": [("Log the invoice", 3, 0.1, 0.0), ("Match to purchase order", 41, 0.3, 0.22),
                  ("Manager approval", 9, 0.1, 0.05), ("Schedule payment", 6, 0.1, 0.0)],
        "seed": 11,
    },
    "onboarding": {
        "team": "Operations",
        "name": "Clinician onboarding",
        "item": "packet",
        "guess": "Credential review takes too long",
        "slow": "Check the documents",
        "source": "application form",
        "target": "staff roster",
        "steps": [("Collect the packet", 14, 0.2, 0.0), ("Check the documents", 52, 0.5, 0.35),
                  ("Credential review", 20, 1.2, 0.04), ("Create system access", 11, 0.3, 0.0)],
        "seed": 23,
    },
    "referrals": {
        "team": "Clinical",
        "name": "New patient referrals",
        "item": "referral",
        "guess": "Scheduling is the hold-up",
        "slow": "Intake check",
        "source": "referral fax queue",
        "target": "scheduling system",
        "steps": [("Read the referral", 4, 0.2, 0.0), ("Intake check", 29, 0.3, 0.28),
                  ("Verify insurance", 12, 0.4, 0.08), ("Book the visit", 8, 0.2, 0.0)],
        "seed": 37,
    },
}

VENDORS = ["Northfield Supply", "Cobalt Linen", "Juniper Labs", "Harbor Courier", "Ashgrove IT"]
PEOPLE = ["A. Rivera", "B. Okafor", "C. Lindqvist", "D. Haddad", "E. Moreau", "F. Tanaka",
          "G. Novak", "H. Mensah", "I. Castillo", "J. Petrov", "K. Sorensen", "L. Abara",
          "M. Duarte", "N. Kowalski", "O. Ferreira", "P. Nakamura"]


def history(flow_id: str) -> list[dict]:
    flow = FLOWS[flow_id]
    rng = random.Random(flow["seed"])
    rows = []
    for n in range(80):
        ready = START + timedelta(days=rng.randrange(WEEKS * 5) // 5 * 7 + rng.randrange(5),
                                  hours=rng.random() * 8)
        for step, wait, work, back in flow["steps"]:
            returned = int(rng.random() < back)
            started = ready + timedelta(hours=wait * (rng.uniform(0.4, 1.6) + 0.5 * returned))
            done = started + timedelta(hours=work * rng.uniform(0.6, 1.4))
            rows.append({"item": f"H{n:03d}", "step": step, "ready": ready, "started": started,
                         "done": done, "returned": returned})
            ready = done
    return rows


def _invoices() -> list[dict]:
    rows = []
    for n in range(16):
        amount = 240 + n * 135
        rows.append({"id": f"INV-{4101 + n}", "vendor": VENDORS[n % 5], "po": f"PO-{880 + n}",
                     "amount": amount, "po_vendor": VENDORS[n % 5], "po_amount": amount})
    rows[2]["amount"] += 85
    rows[5].update(po="", po_vendor="", po_amount=None)
    rows[9].update(vendor=rows[4]["vendor"], po=rows[4]["po"], amount=rows[4]["amount"],
                   po_vendor=rows[4]["po_vendor"], po_amount=rows[4]["po_amount"])
    rows[12]["po_vendor"] = VENDORS[(12 + 1) % 5]
    return rows


def _onboarding() -> list[dict]:
    rows = [{"id": f"PKT-{301 + n}", "person": PEOPLE[n], "start_date": "2027-01-18",
             "license_no": f"RN-{55120 + n}", "license_expires": "2028-06-30",
             "background_check": "clear", "work_eligibility": "on file"} for n in range(12)]
    rows[1]["license_expires"] = "2027-01-02"
    rows[4]["background_check"] = "pending"
    rows[7]["license_no"] = ""
    rows[10]["work_eligibility"] = ""
    return rows


def _referrals() -> list[dict]:
    rows = [{"id": f"REF-{7001 + n}", "patient": PEOPLE[n], "birth_date": f"19{60 + n}-04-1{n % 10}",
             "reason": "physical therapy", "referrer": "Elm Street Clinic",
             "insurance_id": f"MBR{90210 + n}"} for n in range(14)]
    rows[3]["insurance_id"] = ""
    rows[6]["reason"] = ""
    rows[8].update(patient=rows[2]["patient"], birth_date=rows[2]["birth_date"])
    rows[11]["referrer"] = ""
    return rows


QUEUES = {"invoices": _invoices, "onboarding": _onboarding, "referrals": _referrals}

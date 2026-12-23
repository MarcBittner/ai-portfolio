"""Invented health systems, messages and work items."""
from . import hl7

SITES = [
    {"id": "lakeshore", "name": "Lakeshore Health", "go_live_in": 9, "signoffs": {"downtime": True, "support": False}},
    {"id": "cedar", "name": "Cedar Ridge Medical", "go_live_in": 23, "signoffs": {"downtime": False, "support": False}},
    {"id": "harbor", "name": "Harbor Valley Cancer Center", "go_live_in": None,
     "signoffs": {"downtime": True, "support": True}},
]

# Site test code -> lab test code, as built in the interface engine.
CROSSWALK = {
    "lakeshore": {"LAB7001": "MRD-BM"},
    "cedar": {"ONC100": "MRD-BM", "ONC101": "MRD-BLOOD"},
    "harbor": {"MRDBM": "MRD-BM", "MRDPB": "MRD-BLOOD"},
}

# Every site must pass an order for each of these before it goes live.
TEST_ORDERS = {
    "lakeshore": ["LAB7001", "LAB7002"],
    "cedar": ["ONC100", "ONC101"],
    "harbor": ["MRDBM", "MRDPB"],
}


def messages() -> list[dict]:
    rows = [
        ("M1001", "harbor", "order", hl7.order("M1001", "HARBOR", "H-4410", "HV-90012", "MRDBM", "1518000001", "BM")),
        ("M1002", "harbor", "order", hl7.order("M1002", "HARBOR", "H-4471", "HV-90013", "MRDPB", "1518000001", "BLD")),
        ("M1003", "lakeshore", "order", hl7.order("M1003", "LAKE", "L-2201", "LK-55001", "LAB7002", "1518000002", "BLD")),
        ("M1004", "harbor", "result", hl7.result("M1004", "HARBOR", "H-4410", "", "F-31001")),
        ("M1005", "cedar", "order", hl7.order("M1005", "CEDAR", "C-0094", "CR-12001", "ONC100", "", "BM")),
        ("M1006", "harbor", "order", hl7.order("M1006", "HARBOR", "H-4410", "HV-90012", "MRDBM", "1518000001", "BM")),
        ("M1007", "lakeshore", "order", hl7.order("M1007", "LAKE", "L-2210", "LK-55002", "LAB7002", "1518000002", "BLD")),
        ("M1008", "harbor", "order", hl7.order("M1008", "HARBOR", "H-4502", "HV-90014", "MRDBM", "1518000001", "")),
    ]
    return [{"id": i, "site": s, "kind": k, "raw": raw, "status": "new"} for i, s, k, raw in rows]


# The order a result answers, keyed by the lab's filler order number.
FILLER_ORDERS = {"F-31001": "HV-90012"}

CORRECTED = {
    "M1005": hl7.order("M1005", "CEDAR", "C-0094", "CR-12001", "ONC100", "1518000003", "BM"),
    "M1008": hl7.order("M1008", "HARBOR", "H-4502", "HV-90014", "MRDBM", "1518000001", "BM"),
}


def items() -> list[dict]:
    rows = [
        ("R-1", "Risk", "lakeshore", "Second test code not yet built in the interface", "Integration engineering", -2),
        ("R-2", "Dependency", "cedar", "Vendor to confirm upgrade window before testing", "Epic Aura vendor", 4),
        ("R-3", "Action", "lakeshore", "Support team to accept the go-live handoff", "Customer support lead", 3),
        ("R-4", "Issue", "harbor", "Result delivery alert goes to a shared mailbox only", "Production support", -5),
    ]
    return [{"id": i, "type": t, "site": s, "title": title, "owner": o, "due_in": d, "open": True}
            for i, t, s, title, o, d in rows]

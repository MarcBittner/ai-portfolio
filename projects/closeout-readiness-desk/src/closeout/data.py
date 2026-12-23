"""Invented sample portfolio. Dates are offsets from today so the ageing report stays meaningful."""
from datetime import date, timedelta

DOCS = {
    "po": "Customer purchase order",
    "delivery": "Signed delivery receipt",
    "inspection": "Field inspection report",
    "test_report": "Field test report",
    "commissioning": "Commissioning record",
    "om_manual": "O&M manual and as-built drawings",
    "lien_waiver": "Conditional lien waiver",
}
BASE = ["po", "delivery", "inspection", "test_report", "commissioning"]


def _project(pid, customer, site, equipment, serial, age, po, rep, manager, extra=(), missing=(), cos=(),
             order=None, inspection=None, report_serial=None, actions=(), stage="open"):
    total = po + sum(c["amount"] for c in cos if c["status"] == "approved")
    required = BASE + list(extra)
    return {
        "id": pid, "customer": customer, "site": site, "equipment": equipment, "serial": serial,
        "manufactured": (date.today() - timedelta(days=age)).isoformat(), "po_amount": po,
        "order_amount": total if order is None else order, "rep": rep, "manager": manager,
        "required": required, "received": [d for d in required if d not in missing],
        "inspection": {"signed_by": rep, "open_items": [], **(inspection or {})},
        "report_serial": report_serial or serial, "change_orders": [dict(c) for c in cos],
        "actions": [{"text": t, "owner": o, "blocks_billing": b, "done": False} for t, o, b in actions],
        "stage": stage, "log": [],
    }


def sample() -> dict:
    cable = {"number": "CO-1", "title": "Added cable lugs and bus extension", "amount": 8400, "status": "approved"}
    relay = {"number": "CO-2", "title": "Relay settings rework on site", "amount": 3150, "status": "pending"}
    rows = [
        _project("P-24102", "Harbor Point Data Center", "Building B electrical room", "15 kV switchgear lineup",
                 "SG-88121", 74, 486000, "D. Okafor", "R. Lindqvist", extra=["om_manual"]),
        _project("P-24107", "Cedar Valley Water Authority", "Intake pump station", "480 V switchboard",
                 "SB-55310", 96, 138500, "M. Haddad", "R. Lindqvist", extra=["lien_waiver"],
                 inspection={"signed_by": "", "open_items": ["Ground bus bond not torqued and marked"]}),
        _project("P-24111", "Northfield Regional Hospital", "Central plant", "Automatic transfer switch, 3000 A",
                 "TS-20417", 61, 212000, "D. Okafor", "S. Moreau", cos=[cable], order=212000),
        _project("P-24115", "Ridgeline Logistics", "Distribution hall 3", "Panelboard package (12)",
                 "PB-73004", 43, 64800, "A. Petrov", "S. Moreau", missing=["delivery"]),
        _project("P-24118", "Summit Fabrication Works", "Line 2 expansion", "5 kV motor control center",
                 "MC-31877", 88, 174200, "A. Petrov", "R. Lindqvist", report_serial="MC-31787",
                 cos=[relay]),
        _project("P-24121", "Alder Street Transit Depot", "Charging yard", "480 V switchboard", "SB-55388", 35,
                 156000, "M. Haddad", "S. Moreau", missing=["commissioning", "test_report"],
                 actions=[("Schedule load-bank test with the utility", "M. Haddad", True),
                          ("Send spare-fuse list to customer", "Platform Administrator", False)]),
        _project("P-24124", "Bluewater Cold Storage", "Freezer annex", "Unit substation", "US-11092", 52, 298750,
                 "D. Okafor", "R. Lindqvist", extra=["lien_waiver"]),
        _project("P-24097", "Kestrel Semiconductor", "Fab support building", "38 kV switchgear lineup", "SG-88054",
                 118, 912000, "A. Petrov", "S. Moreau", stage="invoiced"),
        _project("P-24089", "Granite County Schools", "High school addition", "Switchboard and panelboards",
                 "SB-55120", 140, 87300, "M. Haddad", "R. Lindqvist", stage="closed"),
    ]
    return {p["id"]: p for p in rows}

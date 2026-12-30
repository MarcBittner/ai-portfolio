"""Invented data for one engineering change."""

CHANGE = {"id": "ECO-214", "assembly": "AS-4410", "title": "Actuator bracket assembly",
          "from_rev": "B", "to_rev": "C", "replaced": ["FS-0832"]}

PLM_BOM = """BR-1001,C,1,Northfield Machining
PL-2200,B,2,Northfield Machining
BU-0415,A,4,Harbor Bearing
FS-0840,A,8,Keel Fastener
SE-3301,B,1,Ridgeline Seals"""

ERP_BOM = """BR-1001,B,1,Northfield Machining
PL-2200,B,2,Northfield Machining
BU-0415,A,2,Harbor Bearing
FS-0832,A,8,Keel Fastener
SE-3301,B,1,Coastal Polymer"""

PLM_ROUTING = """10,Machine bracket,C
20,Weld plates,B
30,Penetrant inspection,A
40,Assemble and torque,C"""

ERP_ROUTING = """10,Machine bracket,B
20,Weld plates,B
40,Assemble and torque,C"""

APPROVED = {
    "BR-1001": ["Northfield Machining"],
    "PL-2200": ["Northfield Machining", "Summit Plate"],
    "BU-0415": ["Harbor Bearing"],
    "FS-0832": ["Keel Fastener"],
    "FS-0840": ["Keel Fastener"],
    "SE-3301": ["Ridgeline Seals"],
}

ORDERS = [
    {"id": "WO-7781", "kind": "work", "part": "AS-4410", "rev": "B", "qty": 6, "status": "in process"},
    {"id": "WO-7802", "kind": "work", "part": "AS-4410", "rev": "B", "qty": 12, "status": "not started"},
    {"id": "PO-5520", "kind": "purchase", "part": "FS-0832", "rev": "A", "qty": 200, "status": "open"},
    {"id": "PO-5533", "kind": "purchase", "part": "BU-0415", "rev": "A", "qty": 40, "status": "open"},
]

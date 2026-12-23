"""Invented hospital pharmacy records."""

HOSPITALS = {
    "northfield": {"name": "Northfield Medical Center", "beds": 420, "agents": ["diversion", "shortage", "purchasing"]},
    "lakeside": {"name": "Lakeside Community Hospital", "beds": 96, "agents": ["diversion", "shortage"]},
}

CABINET = {
    "northfield": [
        {"user": "RN-204", "unit": "ICU", "drug": "fentanyl", "removed": 61, "documented": 52, "peer_removed": 24},
        {"user": "RN-118", "unit": "ICU", "drug": "fentanyl", "removed": 27, "documented": 27, "peer_removed": 24},
    ],
    "lakeside": [
        {"user": "RN-031", "unit": "Med-Surg", "drug": "oxycodone", "removed": 33, "documented": 29,
         "peer_removed": 19},
    ],
}

WASTE = {
    "RN-204": {"wastes": 14, "unwitnessed": 6},
    "RN-118": {"wastes": 5, "unwitnessed": 0},
    "RN-031": {"wastes": 7, "unwitnessed": 1},
}

SHORTAGES = {
    "heparin": {"drug": "Heparin 5,000 unit vial", "status": "allocation", "resupply_days": 21,
                "alternatives": ["enoxaparin 40 mg syringe", "heparin 5,000 unit prefilled syringe"]},
}

STOCK = {
    "northfield": {"heparin": {"on_hand": 940, "daily_use": 118}},
    "lakeside": {"heparin": {"on_hand": 610, "daily_use": 26}},
}

INVOICES = {
    "northfield": [
        {"drug": "sugammadex 200 mg vial", "units": 180, "paid": 98.40, "contract": 84.10},
        {"drug": "ceftriaxone 1 g vial", "units": 900, "paid": 1.62, "contract": 1.62},
        {"drug": "iv acetaminophen 1 g", "units": 640, "paid": 13.05, "contract": 11.20},
    ],
}

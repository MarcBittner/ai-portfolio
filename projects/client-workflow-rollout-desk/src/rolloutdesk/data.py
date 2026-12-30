"""Invented wholesaler, catalogue and hand-labelled incoming orders."""

CLIENT = "Harbor Fittings (invented)"

CATALOGUE = {
    "HF-100": {"name": "brass elbow", "case": 24},
    "HF-200": {"name": "copper coupler", "case": 50},
    "HF-310": {"name": "ball valve", "case": 12},
    "HF-420": {"name": "hose clamp", "case": 100},
    "HF-530": {"name": "pipe tape", "case": 48},
}

STEPS = [
    {"id": "portal", "name": "Portal order arrives", "input": "structured", "per_week": 140, "minutes": 4, "mistake": "low"},
    {"id": "email", "name": "Email or phone-note order is retyped", "input": "free_text", "per_week": 90, "minutes": 7, "mistake": "high"},
    {"id": "stock", "name": "Check the item code and case size", "input": "structured", "per_week": 230, "minutes": 2, "mistake": "low"},
    {"id": "credit", "name": "Extend credit to a late payer", "input": "judgement", "per_week": 6, "minutes": 20, "mistake": "high"},
    {"id": "confirm", "name": "Send the confirmation", "input": "structured", "per_week": 230, "minutes": 2, "mistake": "low"},
]


def _o(oid, channel, po, customer, body, sku, qty, date):
    truth = {"sku": sku, "qty": qty, "date": date}
    return {"id": oid, "channel": channel, "po": po, "customer": customer, "body": body, "truth": truth}


def _p(oid, po, customer, sku, qty, date):
    o = _o(oid, "portal", po, customer, "", sku, qty, date)
    o["payload"] = {"item_code": sku, "units": str(qty), "ship_by": date}
    return o


# Messages were received on Wednesday 2026-12-30.
RECEIVED = "2026-12-30"

ORDERS = [
    _p("m01", "PO-7001", "Northside Plumbing", "HF-100", 48, "2027-01-08"),
    _p("m02", "PO-7002", "Cole & Daughters", "HF-310", 24, "2027-01-11"),
    _o("m03", "email", "PO-7003", "Bay Mechanical", "Please send 60 units of HF-200 by 2027-01-07. Thanks", "HF-200", 60, "2027-01-07"),
    _o("m04", "email", "PO-7004", "Ridge Builders", "Need 2 cases of brass elbow, deliver 2027-01-12.", "HF-100", 48, "2027-01-12"),
    _o("m05", "email", "PO-7005", "Ortiz Supply", "Order: hose clamp, qty 300, by Jan 14.", "HF-420", 300, "2027-01-14"),
    _o("m06",
       "phone note", "PO-7006", "Lakeview HVAC", "Caller wants 10 ball valve... no, make that 16. Ship 2027-01-06.",
       "HF-310", 16, "2027-01-06"),
    _o("m07", "email", "PO-7007", "Summit Pipe", "Can we get 96 pipe tape for next Friday?", "HF-530", 96, "2027-01-08"),
    _p("m08", "PO-7008", "Bay Mechanical", "HF-420", 500, "2027-01-15"),
    _o("m09", "email", "PO-7009", "Northside Plumbing", "Another twenty copper coupler please, by Jan 9.", "HF-200", 20, "2027-01-09"),
    _o("m10", "email", "PO-7010", "Cole & Daughters", "3 cases HF-310 needed 2027-01-13", "HF-310", 36, "2027-01-13"),
    _o("m11", "phone note", "PO-7011", "Ridge Builders", "Wants the usual elbows, will confirm number later.", None, None, None),
    _o("m12", "email", "PO-7012", "Ortiz Supply", "Please ship 12 ball valve on 2027-01-18.", "HF-310", 12, "2027-01-18"),
    _o("m13", "email", "PO-7013", "Summit Pipe", "Send 200 hose clamp by Jan 8. Changed my mind: 250.", "HF-420", 250, "2027-01-08"),
    _o("m14", "email", "PO-7014", "Lakeview HVAC", "1 case pipe tape for Jan 15", "HF-530", 48, "2027-01-15"),
    _o("m15", "email", "PO-7015", "Bay Mechanical", "We need 40 brass elbow by 2027-01-20.", "HF-100", 40, "2027-01-20"),
    _o("m16", "email", "PO-7016", "Northside Plumbing", "100 units copper coupler, next Monday please", "HF-200", 100, "2027-01-04"),
    _p("m17", "PO-7017", "Summit Pipe", "HF-530", 144, "2027-01-19"),
    _o("m18", "email", "PO-7001", "Northside Plumbing", "Confirming PO-7001: 48 brass elbow by 2027-01-08.", "HF-100", 48, "2027-01-08"),
]

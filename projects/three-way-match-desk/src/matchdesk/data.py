"""Invented purchase orders, goods receipts and supplier invoices, with the faults a connector sync brings. Money is in cents."""

# po_number, line, supplier, part, qty_ordered, unit_price_cents
PO_LINES = [
    ("PO-2001", 1, "Harbor Alloys", "Stainless plate 12 mm", 40, 31_250),
    ("PO-2001", 2, "Harbor Alloys", "Stainless bar 50 mm", 25, 8_400),
    ("PO-2002", 1, "Mesa Instruments", "Pressure transmitter", 12, 118_000),
    ("PO-2003", 1, "Bluff Fasteners", "Flange bolt set", 500, 215),
    ("PO-2004", 1, "Cinder Cabling", "Instrument cable, metre", 900, 340),
    ("PO-2005", 1, "Harbor Alloys", "Forged nozzle blank", 6, 462_000),
    ("PO-2006", 1, "Orchard Machining", "Machined bracket", 80, 4_950),
    ("PO-2007", 1, "Mesa Instruments", "Thermocouple assembly", 60, 9_700),
    ("PO-2008", 1, "Bluff Fasteners", "Spiral wound gasket", 200, 1_180),
    ("PO-2009", 1, "Orchard Machining", "Pump adapter plate", 10, 27_500),
]

# receipt_id, po_number, line, qty_received, qty_rejected, received_on, sync_batch
_RECEIPTS = [
    ("RC-501", "PO-2001", 1, 40, 0, "2030-03-02", 1),
    ("RC-502", "PO-2001", 2, 25, 0, "2030-03-02", 1),
    ("RC-503", "PO-2002", 1, 8, 0, "2030-03-03", 1),
    ("RC-504", "PO-2003", 1, 500, 0, "2030-03-04", 1),
    ("RC-505", "PO-2004", 1, 900, 0, "2030-03-04", 1),
    ("RC-506", "PO-2005", 1, 6, 2, "2030-03-05", 1),
    ("RC-507", "PO-2006", 1, 80, 0, "2030-03-06", 1),
    ("RC-508", "PO-2007", 1, 30, 0, "2030-03-06", 1),
    ("RC-509", "PO-2008", 1, 200, 0, "2030-03-07", 1),
]
# A retried sync sends some rows again.
RECEIPTS = _RECEIPTS + [(*r[:6], 2) for r in _RECEIPTS if r[0] in ("RC-503", "RC-508", "RC-509")]

# invoice_no, vendor, po_ref as typed on the invoice, line, qty_billed, unit_price_cents
INVOICE_LINES = [
    ("HA-7781", "Harbor Alloys", "PO-2001", 1, 40, 31_250),
    ("HA-7781", "Harbor Alloys", "PO-2001", 2, 25, 8_568),
    ("MI-330", "Mesa Instruments", "PO-2002", 1, 12, 118_000),
    ("BF-9012", "Bluff Fasteners", "po 2003", 1, 500, 215),
    ("CC-118", "Cinder Cabling", "2004", 1, 900, 362),
    ("HA-7802", "Harbor Alloys", "PO-2005", 1, 6, 462_000),
    ("OM-41", "Orchard Machining", "PO-2006", 1, 80, 4_950),
    ("OM-41R", "Orchard Machining", "PO-2006", 1, 80, 4_950),
    ("MI-341", "Mesa Instruments", "PO-2007", 1, 60, 9_700),
    ("BF-9020", "Bluff Fasteners", "PO#2008", 1, 200, 1_180),
    ("OM-44", "Orchard Machining", "PO-2009", 1, 10, 27_500),
    ("CC-131", "Cinder Cabling", "PO-2099", 1, 50, 340),
]

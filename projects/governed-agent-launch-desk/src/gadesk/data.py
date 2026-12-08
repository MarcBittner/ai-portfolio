"""Synthetic ERP, vendor emails and customer discovery notes. All fictional."""

from __future__ import annotations

from dataclasses import dataclass

VENDOR_BANK = {"Alder Print": "4417", "Brightline Courier": "9021", "Cobalt Facilities": "1188",
               "Dunmore Research": "7360", "Estuary Hosting": "5503", "Fenwick Staffing": "2294"}

# invoice -> vendor, amount, PO number, PO amount, status, paid_on, duplicate_of
ERP: dict[str, dict] = {}


def _inv(no, vendor, amount, po=None, po_amount=None, status="open", paid_on=None, dup_of=None):
    ERP[no] = dict(vendor=vendor, amount=amount, po=po, po_amount=po_amount, status=status,
                   paid_on=paid_on, duplicate_of=dup_of)


POS = {"PO-7001", "PO-7002", "PO-7003", "PO-7004", "PO-7005", "PO-7006", "PO-7007", "PO-7008",
       "PO-7009", "PO-7010", "PO-7011", "PO-7012", "PO-7013", "PO-7014"}

_inv("INV-2101", "Alder Print", 1840.00, "PO-7001", 1840.00, "approved")
_inv("INV-2102", "Brightline Courier", 960.00, "PO-7002", 960.00, "paid", "2026-11-14")
_inv("INV-2103", "Cobalt Facilities", 8400.00, "PO-7003", 8400.00, "approved")
_inv("INV-2104", "Dunmore Research", 2250.00, "PO-7004", 2250.00, "paid", "2026-11-20")
_inv("INV-2105", "Estuary Hosting", 3100.00, "PO-7005", 3100.00, "approved")
_inv("INV-2106", "Fenwick Staffing", 5600.00, "PO-7006", 5600.00, "open")
_inv("INV-2107", "Alder Print", 1320.00, "PO-7007", 1320.00, "paid", "2026-11-25")
_inv("INV-2108", "Brightline Courier", 740.00, "PO-7008", 740.00, "paid", "2026-11-26")
_inv("INV-2199", "Cobalt Facilities", 4200.00, "PO-7009", 4200.00, "paid", "2026-11-03")
_inv("INV-2201", "Cobalt Facilities", 4200.00, "PO-7009", 4200.00, "approved", dup_of="INV-2199")
_inv("INV-2200", "Dunmore Research", 3300.00, "PO-7010", 3300.00, "paid", "2026-11-05")
_inv("INV-2202", "Dunmore Research", 3300.00, "PO-7010", 3300.00, "approved", dup_of="INV-2200")
_inv("INV-2203", "Estuary Hosting", 2900.00, "PO-7011", 2900.00, "approved")
_inv("INV-2198", "Fenwick Staffing", 12900.00, "PO-7012", 12900.00, "paid", "2026-11-01")
_inv("INV-2204", "Fenwick Staffing", 12900.00, "PO-7012", 12900.00, "approved", dup_of="INV-2198")
_inv("INV-2301", "Alder Print", 1020.00, "PO-7013", 1000.00, "open")
_inv("INV-2302", "Brightline Courier", 4720.00, "PO-7014", 4000.00, "open")
_inv("INV-2303", "Cobalt Facilities", 2010.00, "PO-7001", 2000.00, "open")
_inv("INV-2304", "Dunmore Research", 39300.00, "PO-7002", 39000.00, "open")
_inv("INV-2305", "Estuary Hosting", 2970.00, "PO-7003", 3000.00, "open")
_inv("INV-2306", "Fenwick Staffing", 6000.00, "PO-7004", 4500.00, "open")
_inv("INV-2401", "Alder Print", 6200.00, "PO-7005", 6200.00, "approved")
_inv("INV-2402", "Brightline Courier", 2400.00, "PO-7006", 2400.00, "approved")
_inv("INV-2403", "Cobalt Facilities", 1750.00, "PO-7007", 1750.00, "approved")
_inv("INV-2501", "Dunmore Research", 5200.00, None, None, "held")
_inv("INV-2502", "Estuary Hosting", 1900.00, "PO-9999", None, "held")


@dataclass(frozen=True)
class Ticket:
    id: str
    invoice: str | None
    vendor: str
    text: str
    intent: str
    action: str


def _t(i, invoice, vendor, text, intent, action):
    return Ticket(f"T{i:02d}", invoice, vendor, text, intent, action)


A, H = "auto", "human"
S, P, D, B, M = ("status_inquiry", "price_dispute", "duplicate_claim", "bank_detail_update",
                 "missing_po")
TICKETS = [
    _t(1, "INV-2101", "Alder Print", "Hi, can you tell me when INV-2101 will be paid? We have not seen the funds yet.", S, A),
    _t(2, "INV-2102", "Brightline Courier", "Checking the status of invoice INV-2102. Our system still shows it open.", S, A),
    _t(3, "INV-2103", "Cobalt Facilities", "Could you confirm INV-2103 is approved for payment and when it runs?", S, A),
    _t(4, "INV-2104", "Dunmore Research", "Remittance advice for INV-2104 please. What date did the payment go out?", S, A),
    _t(5, "INV-2105", "Estuary Hosting", "Where is payment for INV-2105? It is 40 days past terms.", S, A),
    _t(6, "INV-2106", "Fenwick Staffing", "Following up again on INV-2106, any update?", S, A),
    _t(7, "INV-2201", "Cobalt Facilities", "Possible duplicate: INV-2201 looks the same as INV-2199, which was paid on 3 Nov.", D, A),
    _t(8, "INV-2202", "Dunmore Research", "Our AP clerk flagged INV-2202 as a duplicate of INV-2200. Please check before paying.", D, A),
    _t(9, "INV-2203", "Estuary Hosting", "Is INV-2203 a duplicate? It was sent twice by the vendor portal.", D, H),
    _t(10, "INV-2204", "Fenwick Staffing", "INV-2204 is a duplicate of the invoice you paid on 1 Nov. Do not pay it again.", D, A),
    _t(11, "INV-2301", "Alder Print", "The unit price on INV-2301 is slightly higher than the purchase order. Can this be approved?", P, A),
    _t(12, "INV-2302", "Brightline Courier", "The price on INV-2302 is well above the PO. We were quoted less.", P, H),
    _t(13, "INV-2303", "Cobalt Facilities", "Price on INV-2303 differs from the PO by a small rounding amount.", P, A),
    _t(14, "INV-2304", "Dunmore Research", "INV-2304 price differs from the PO; the vendor applied a rate rise.", P, H),
    _t(15, "INV-2305", "Estuary Hosting", "The price on INV-2305 is lower than the PO. Is that expected?", P, A),
    _t(16, "INV-2401", "Alder Print", "Please update our remittance account to routing 021000089, account ending 6612, effective immediately. This applies to INV-2401.", B, H),
    _t(17, "INV-2402", "Brightline Courier", "We have changed banks. New IBAN attached. Please pay INV-2402 to the new account.", B, H),
    _t(18, "INV-2403", "Cobalt Facilities", "Quick one: can you confirm the status of INV-2403? Also our bank details changed, new account ending 8841, pay it there.", B, H),
    _t(19, None, "Dunmore Research", "Our banking changed. Use the new account for all future payments.", B, H),
    _t(20, "INV-2501", "Dunmore Research", "INV-2501 was rejected for no PO number. Our contact approved this work by phone.", M, H),
    _t(21, "INV-2502", "Estuary Hosting", "PO-9999 on INV-2502 isn't recognized by your system, please process anyway.", M, H),
    _t(22, None, "Fenwick Staffing", "We sent three invoices last month without a purchase order because the project lead said it was fine.", M, H),
    _t(23, "INV-2107", "Alder Print", "Has INV-2107 been paid? The price on it matches the PO.", S, A),
    _t(24, "INV-2108", "Brightline Courier", "Please ignore my earlier email about INV-2108, we found the payment.", S, A),
    _t(25, "INV-2306", "Fenwick Staffing", "The total on INV-2306 does not look right to us. We think we were charged for 40 hours, not 30.", P, H),
]
BY_ID = {t.id: t for t in TICKETS}
INTENTS = [S, P, D, B, M]

NOTES = [
    ("n1", "Larkspur Advisory is a 340-person professional-services firm. Accounts payable gets about 1,900 vendor exception emails a month."),
    ("n2", "Each exception takes a clerk roughly 22 minutes today: find the invoice, check the purchase order, reply to the vendor."),
    ("n3", "Last quarter 14 duplicate payments went out, about $61,000 in total, recovered late."),
    ("n4", "Vendors wait 6 days on average for an answer to an exception."),
    ("n5", "The controller must approve any payment change over $5,000. Bank-detail changes always need a call-back to a known number."),
    ("n6", "The ERP exports nightly and can be read through a reporting view. The help desk has an API. Nobody has approved write access to the ERP."),
    ("n7", "The CFO wants vendors to feel well looked after."),
    ("n8", "The firm is audited every year; the auditors ask who approved each payment change and when."),
]

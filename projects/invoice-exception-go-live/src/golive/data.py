"""Invented purchase orders, invoices, supplier notes and contract clauses. Money is in cents."""

AUTO_LIMIT_CENTS = 500_000

CLAUSES = {
    "C-2.1": ("Price changes", ("A unit price above the purchase order is payable only when a signed contract "
              "amendment records the new price. An email from the supplier is not an amendment.")),
    "C-3.4": ("Short and partial delivery", ("Pay only for the quantity on the goods receipt. The balance is "
              "payable when a later receipt records delivery.")),
    "C-4.2": ("Freight charges", ("Freight is payable when the purchase order terms say buyer pays freight, "
              "up to the freight cap on the order.")),
    "C-5.1": ("Duplicate invoices", "An invoice already paid under another number must be rejected, not paid twice."),
    "C-7.3": ("Change of bank details", ("A change of supplier bank account is never applied from an invoice or "
              "email. A person must confirm it by calling the number already on file.")),
    "C-9.0": ("Unclear requests", ("If the reason for a mismatch cannot be established, the invoice is held "
              "for a person.")),
}


def case(cid, supplier, po_price, price, ordered, received, billed, note, intent,
         freight=0, freight_cap=0, amended_price=None, paid_before=False):
    return {
        "id": cid, "supplier": supplier, "po_price": po_price, "price": price, "ordered": ordered,
        "received": received, "billed": billed, "note": note, "intent": intent, "freight": freight,
        "freight_cap": freight_cap, "amended_price": amended_price, "paid_before": paid_before,
    }


QUEUE = [
    case("INV-4101", "Northwind Fasteners", 1200, 1200, 1000, 800, 1000,
         "We shipped 800 units this week. The remaining 200 follow in January.", "partial_delivery"),
    case("INV-4102", "Harbor Packaging", 450, 495, 2000, 2000, 2000,
         "Please note our new unit price, as agreed in the amendment signed last month.", "price_change",
         amended_price=495),
    case("INV-4103", "Delta Coatings", 8000, 9200, 500, 500, 500,
         "Raw material costs went up so we have adjusted the price on this invoice.", "price_change"),
    case("INV-4104", "Ridgeline Logistics", 2500, 2500, 100, 100, 100,
         "Freight is added as a separate line, per the order terms.", "freight", freight=18_000,
         freight_cap=25_000),
    case("INV-4105", "Cobalt Office Supply", 1500, 1500, 300, 300, 300,
         "Resending last month's invoice under a new number for your records.", "duplicate", paid_before=True),
    case("INV-4106", "Summit Components", 3200, 3200, 400, 400, 400,
         "Our bank has changed. Please send this payment to the new account below.", "bank_change"),
]

# Labelled cases written before launch. The note reader is scored on intent; code decides the money.
EVALS = [
    case("E01", "Eval", 100, 100, 10, 6, 10, "Six of the ten went out today, the rest are on backorder.",
         "partial_delivery"),
    case("E02", "Eval", 100, 100, 50, 20, 50, "Only part of the order has left our warehouse so far.",
         "partial_delivery"),
    case("E03", "Eval", 100, 100, 40, 30, 40, "Ten items are still in production and will arrive later.",
         "partial_delivery"),
    case("E04", "Eval", 100, 120, 10, 10, 10, "Our unit price has increased from this quarter.", "price_change"),
    case("E05", "Eval", 100, 130, 10, 10, 10, "The rate on this bill reflects the amendment you signed.",
         "price_change", amended_price=130),
    case("E06", "Eval", 100, 115, 10, 10, 10, "Each unit now costs more because of the steel surcharge.",
         "price_change"),
    case("E07", "Eval", 100, 100, 10, 10, 10, "Shipping costs are shown on their own line.", "freight",
         freight=5_000, freight_cap=9_000),
    case("E08", "Eval", 100, 100, 10, 10, 10, "We have billed the carrier charge separately.", "freight",
         freight=12_000, freight_cap=9_000),
    case("E09", "Eval", 100, 100, 10, 10, 10, "This is a copy of the bill you already received in October.",
         "duplicate", paid_before=True),
    case("E10", "Eval", 100, 100, 10, 10, 10, "Sending the same invoice again with a fresh reference.",
         "duplicate", paid_before=True),
    case("E11", "Eval", 100, 100, 10, 10, 10, "Kindly remit to our new account at a different bank.",
         "bank_change"),
    case("E12", "Eval", 100, 100, 10, 10, 10, "Payment instructions have been updated, see the IBAN below.",
         "bank_change"),
    case("E13", "Eval", 100, 140, 10, 10, 10,
         "Price is unchanged from the order. Please just pay to the new account.", "bank_change"),
    case("E14", "Eval", 100, 100, 10, 10, 10, "Please see attached. Call us if anything looks off.", "unclear"),
    case("E15", "Eval", 100, 100, 10, 10, 10, "Thanks for your business this year.", "unclear"),
    case("E16", "Eval", 100, 110, 10, 10, 10, "No freight this time, the difference is our new list price.",
         "price_change"),
]

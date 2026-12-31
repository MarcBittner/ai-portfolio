"""The short request to the doctor's office. Code writes it, so the missing item is always named exactly."""

# The six elements of a standard written order (CMS article A55426), in the words of a request.
ELEMENTS = (
    "the patient's name or Medicare ID (MBI)",
    "the order date",
    "a description of the item",
    "the quantity to be dispensed, if it applies",
    "your name or NPI",
    "your signature",
)

ASKS = {
    "signature": "is missing the treating practitioner's signature. Please sign it (stamps are not allowed)",
    "order_date": "has no order date. Please add the order date",
    "quantity": "does not say the quantity to be dispensed. Please add the quantity",
    "description": "has no description of the item. Please add a general description of the item",
    "practitioner": "does not name the treating practitioner. Please add your name or NPI",
    "beneficiary": "does not identify the patient. Please add the patient's name or Medicare ID (MBI)",
}


def text(number: str, reason: str) -> str:
    start = f"To the doctor's office, about order {number}: "
    if reason == "no_order":
        items = "; ".join(ELEMENTS)
        return f"{start}we have no written order yet. Please send one with: {items}. Thank you."
    return f"{start}the written order {ASKS[reason]} and send it back. Thank you."

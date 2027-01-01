"""Where each broker's fixed form keeps its labels and its values (points from the top left)."""

FIELDS = ("policy", "company", "vin", "year", "make", "value", "start_date")
FIELD_NAMES = {
    "policy": "Policy number",
    "company": "Insured company",
    "vin": "Vehicle number (VIN)",
    "year": "Model year",
    "make": "Make",
    "value": "Stated value",
    "start_date": "Start date",
}
PAGE = (420, 520)
SIZE = 10


def _stack(labels, x_label, x_value, top, step, width=200):
    return {f: (text, x_label, top + i * step, x_value, top + i * step, width) for i, (f, text) in enumerate(labels)}


def _blocks(labels, top, step):
    """Label above value, two columns."""
    out = {}
    for i, (f, text) in enumerate(labels):
        x, y = 40 + (i % 2) * 190, top + (i // 2) * step
        out[f] = (text, x, y, x, y + 15, 180)
    return out


# field -> (label, label x, label top, value x, value top, width); "signed" is the date the broker signed.
LAYOUTS = {
    "A": _stack(
        [("policy", "Policy no."), ("company", "Named insured"), ("vin", "VIN"), ("year", "Year"),
         ("make", "Make"), ("value", "Stated value"), ("start_date", "Effective date"), ("signed", "Date signed")],
        40, 170, 110, 30),
    "B": _blocks(
        [("company", "Insured"), ("policy", "Policy"), ("vin", "Vehicle identification no."), ("make", "Manufacturer"),
         ("year", "Model year"), ("value", "Value (USD)"), ("start_date", "Add from"), ("signed", "Signed on")],
        110, 55),
    "C": _stack(
        [("company", "Fleet"), ("policy", "Policy ref."), ("make", "Unit make"), ("year", "Unit year"),
         ("vin", "Unit VIN"), ("value", "Insure for"), ("start_date", "Cover starts"), ("signed", "Signed")],
        40, 150, 120, 34),
    "D": _stack(
        [("vin", "SERIAL (VIN)"), ("make", "MAKE"), ("year", "YEAR"), ("value", "AMOUNT"),
         ("company", "ACCOUNT"), ("policy", "POLICY"), ("start_date", "INCEPTION"), ("signed", "DATE")],
        60, 190, 120, 28),
}

# Broker C's new form: the date signed stands where the start date stood.
C_NEW = dict(LAYOUTS["C"])
C_NEW["signed"] = ("Signed", *LAYOUTS["C"]["start_date"][1:])
C_NEW["start_date"] = ("Cover starts", 40, 400, 150, 400, 200)

TITLES = {
    "A": "VEHICLE ADDITION REQUEST",
    "B": "Fleet change form: add a unit",
    "C": "REQUEST TO ADD A TRUCK",
    "D": "SCHEDULE CHANGE - ADD",
}

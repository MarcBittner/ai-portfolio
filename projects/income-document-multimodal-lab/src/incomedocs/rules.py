"""The baseline with no learning: find the printed label, take the word on the same row."""
import re

from .synth import FIELDS

MONEY = re.compile(r"^[\d,]+\.\d\d$")


def extract(doc):
    words = doc.words

    def row(anchor):
        hits = [w for w in words if w.text == anchor]
        if not hits:
            return []
        return [w for w in words if abs(w.y - hits[0].y) < 6 and w.x > hits[0].x]

    out = dict.fromkeys(FIELDS)
    gross = [w for w in row("Gross") if MONEY.match(w.text)]
    ded = [w for w in (row("Total") or row("Withholding")) if MONEY.match(w.text)]
    net = [w for w in row("Net") if MONEY.match(w.text)]
    for name, found, pick in (("gross_pay", gross, 0), ("deductions", ded, 0), ("net_pay", net, 0), ("ytd_gross", gross, 1)):
        if len(found) > pick:
            out[name] = words.index(found[pick])
    name = row("Employee") or row("Name")
    if name:
        out["borrower"] = words.index(name[0])
    date = [w for w in row("Pay") if re.match(r"\d\d/\d\d/\d{4}", w.text)]
    if date:
        out["pay_date"] = words.index(date[0])
    big = [w for w in words if w.h >= 20]
    if big:
        out["employer"] = words.index(big[0])
    return out

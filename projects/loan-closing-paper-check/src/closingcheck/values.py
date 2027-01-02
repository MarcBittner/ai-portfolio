"""Values are read out of the quoted words by code. None means the words do not hold one."""

import re
from datetime import date

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
DATE = re.compile(rf"\b({'|'.join(MONTHS)}) (\d{{1,2}}), (\d{{4}})|\b(\d{{1,2}})/(\d{{1,2}})/(\d{{4}})")
ENTITY = re.compile(r"(?:[A-Z][A-Za-z'&-]*,? )+?(?:LLC|L\.L\.C\.|LP\b|Inc\.|Trust\b)")


def _first(pattern, text):
    m = re.search(pattern, text)
    return float(m.group(1).replace(",", "")) if m else None


def dates(text):
    found = []
    for m in DATE.finditer(text):
        month, day, year, m2, d2, y2 = m.groups()
        try:
            found.append(date(int(year), MONTHS.index(month) + 1, int(day)) if month
                         else date(int(y2), int(m2), int(d2)))
        except ValueError:
            continue
    return found


def a_date(text):
    found = dates(text)
    return found[0].isoformat() if found else None


def megawatts(text):
    m = re.search(r"([\d,]+(?:\.\d+)?) ?(MW\b|kW\b)", text)
    if not m:
        return None
    number = float(m.group(1).replace(",", ""))
    return number / 1000 if m.group(2) == "kW" else number


def megawatt_hours(text):
    return _first(r"([\d,]+(?:\.\d+)?) ?MWh\b", text)


def dollars(text):
    m = re.search(r"(?:\$|USD )([\d,]+(?:\.\d+)?)( million)?", text)
    if not m:
        return None
    return float(m.group(1).replace(",", "")) * (1_000_000 if m.group(2) else 1)


def acres(text):
    return _first(r"([\d,]+(?:\.\d+)?) acres", text)


def years(text):
    return _first(r"\(?(\d+)\)? years", text)


def days(text):
    return _first(r"(\d+) days", text)


def entity(text):
    m = ENTITY.search(text)
    if m:
        return m.group(0)
    return "none" if "none shown" in text else None


def signature(text):
    if "___" in text:
        return "blank"
    return "signed" if "/s/" in text else None


def explained(text):
    return "yes" if "spare capacity for" in text else None


PARSERS = {
    "dated": a_date, "lease_start": a_date, "delivery_start": a_date, "completion": a_date, "report_date": a_date,
    "lapses": a_date, "planned_closing": a_date, "signed_on": a_date,
    "mw": megawatts, "mwh": megawatt_hours, "loan": dollars, "acres": acres,
    "lease_years": years, "min_lease_years": years, "max_age_days": days,
    "borrower_name": entity, "lender": entity, "borrower": entity, "additional_insured": entity, "loss_payee": entity,
    "signature": signature, "spare_explained": explained,
}


def same_name(a, b):
    def plain(name):
        return re.sub(r"[.,]", "", name).lower().split()

    return plain(a) == plain(b)

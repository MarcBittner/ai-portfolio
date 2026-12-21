import re
from datetime import date, datetime

from .feeds import PROPS

NAME_TO_CODE = {v.lower(): k for k, v in PROPS.items()}
STATUS = {
    "occupied": "occupied",
    "occ": "occupied",
    "leased": "occupied",
    "y": "occupied",
    "vacant": "vacant",
    "vac": "vacant",
    "n": "vacant",
    "avail": "vacant",
    "notice": "notice",
}
DATE_FORMATS = ("%m/%d/%Y", "%Y-%m-%d", "%b %d %Y")


class Reject(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code, self.detail = code, detail


def prop_code(v: str) -> str:
    v = str(v).strip()
    code = NAME_TO_CODE.get(v.lower(), v.upper())
    if code not in PROPS:
        raise Reject("unknown_property", f"property {v!r} is not in the portfolio")
    return code


def unit_id(v: str) -> str:
    v = re.sub(r"[\s_-]+", "", str(v).strip().upper())
    m = re.fullmatch(r"([A-Z]?)0*(\d+)", v)
    if not m:
        raise Reject("bad_unit", f"unit {v!r} has no number")
    return f"{m.group(1)}{m.group(2)}"


def bedrooms(v) -> int:
    if isinstance(v, int):
        return v
    s = str(v).strip().lower()
    if s.startswith("studio"):
        return 0
    m = re.match(r"(\d+)", s)
    if not m:
        raise Reject("bad_bedrooms", f"cannot read bedrooms from {v!r}")
    return int(m.group(1))


def rent_cents_from_text(v: str) -> int:
    s = str(v).strip().replace("$", "").replace(" ", "")
    if not s or not re.search(r"\d", s):
        raise Reject("missing_rent", f"rent {v!r} is empty")
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})*,\d{1,2}", s):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    return round(float(s) * 100)


def as_of(v: str) -> date:
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(str(v).strip(), fmt).date()
        except ValueError:
            continue
    raise Reject("bad_date", f"date {v!r} matches no known format")


def status(v: str) -> str:
    s = STATUS.get(str(v).strip().lower())
    if s is None:
        raise Reject("bad_status", f"status {v!r} is not recognised")
    return s


def normalize(feed: str, r: dict) -> dict:
    if feed == "a":
        p, u, b, rent, st, d = (
            r["Property"],
            r["Unit"],
            r["Beds"],
            rent_cents_from_text(r["Monthly Rent"]),
            r["Status"],
            r["As Of"],
        )
    elif feed == "b":
        p, u, b, rent, st, d = (
            r["prop_code"],
            r["unit_no"],
            r["bedrooms"],
            int(r["rent_cents"]),
            r["occ"],
            r["updated"],
        )
    else:
        p, u, b, rent, st, d = (
            r["prop"],
            r["unit"],
            r["beds"],
            rent_cents_from_text(r["rent"]),
            r["status"],
            r["asof"],
        )
    if rent <= 0:
        raise Reject("bad_rent", f"rent {rent / 100:.2f} is not positive")
    return {
        "property": prop_code(p),
        "unit": unit_id(u),
        "bedrooms": bedrooms(b),
        "rent_cents": rent,
        "status": status(st),
        "as_of": as_of(d).isoformat(),
    }

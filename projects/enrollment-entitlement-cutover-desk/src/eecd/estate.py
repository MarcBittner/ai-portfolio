"""Synthetic estate: orders (source of truth), the legacy enrollment records and the new entitlement service records."""
from datetime import date, timedelta

AS_OF = "2026-03-02"

CATALOG = {
    "od-510": {"kind": "course", "course": "510", "days": 120, "mode": "ondemand", "title": "OnDemand course 510"},
    "lo-510": {"kind": "course", "course": "510", "days": 120, "mode": "live", "title": "Live online course 510"},
    "ext-30": {"kind": "extension", "days": 30, "title": "30-day access extension"},
    "cert": {"kind": "attempt", "days": 365, "title": "Certification attempt"},
    "bundle-510-cert": {"kind": "bundle", "parts": ["od-510", "cert"], "title": "Course 510 with certification attempt"},
}

NAMES = {"s01": "Ana", "s02": "Bo", "s03": "Chen", "s04": "Dara", "s05": "Eli", "s06": "Fay", "s07": "Gus",
         "s08": "Hana", "s09": "Ivo", "s10": "Jo", "s11": "Kit", "s12": "Lu"}


def _filler() -> list[dict]:
    out = []
    for i in range(13, 61):
        d = date(2026, 1, 3) + timedelta(days=(i * 3) % 55)
        out.append({"id": f"o{i}", "student": f"s{i:02d}", "sku": "od-510", "date": d.isoformat(), "status": "paid"})
    return out


ORDERS = [
    {"id": "o1", "student": "s01", "sku": "od-510", "date": "2026-01-10", "status": "paid"},
    {"id": "o2", "student": "s02", "sku": "bundle-510-cert", "date": "2026-01-15", "status": "paid"},
    {"id": "o3", "student": "s03", "sku": "od-510", "date": "2026-01-05", "status": "paid"},
    {"id": "o4", "student": "s03", "sku": "ext-30", "date": "2026-04-20", "status": "paid", "course": "510"},
    {"id": "o5", "student": "s04", "sku": "od-510", "date": "2026-01-20", "status": "refunded"},
    {"id": "o6", "student": "s05", "sku": "lo-510", "date": "2026-01-25", "status": "paid", "start": "2026-02-09"},
    {"id": "o7", "student": "s06", "sku": "od-510", "date": "2026-02-01", "status": "transferred", "to": "s07"},
    {"id": "o8", "student": "s08", "sku": "cert", "date": "2026-01-02", "status": "paid"},
    {"id": "o9", "student": "s09", "sku": "od-510", "date": "2026-01-12", "status": "paid"},
    {"id": "o10", "student": "s10", "sku": "od-510", "date": "2026-02-02", "status": "paid"},
    {"id": "o11", "student": "s11", "sku": "od-510", "date": "2026-01-30", "status": "paid"},
    {"id": "o12", "student": "s12", "sku": "od-510", "date": "2026-02-10", "status": "paid"},
    *_filler(),
]

NO_IDP = {"s09"}


def _iso(d: str, tz: str = "-08:00") -> str:
    return f"{d}T00:00:00{tz}"


def build() -> dict:
    from eecd.rules import expected

    exp = expected(ORDERS)
    legacy: dict[tuple[str, str], dict] = {}
    new: dict[tuple[str, str], dict] = {}
    for (stu, item), e in exp.items():
        rec = {"expires": e["expires"], "attempts": e["attempts"]}
        legacy[(stu, item)] = {**rec, "expires": _iso(e["expires"])}
        new[(stu, item)] = {**rec, "subject": None if stu in NO_IDP else f"idp|{stu}"}
    new[("s03", "course:510")]["expires"] = "2026-05-05"
    new[("s08", "attempt:cert")]["attempts"] = 0
    del new[("s10", "course:510")]
    legacy[("s11", "course:510")]["expires"] = _iso(exp[("s11", "course:510")]["expires"]).replace("T00:00:00", "T23:30:00")
    legacy[("s04", "course:510")] = {"expires": _iso("2026-05-20"), "attempts": 0}
    legacy[("s06", "course:510")] = {"expires": _iso("2026-05-31"), "attempts": 0}
    del legacy[("s07", "course:510")]
    return {"legacy": legacy, "new": new, "expected": exp}

"""One adapter per source shape. Each turns a raw row into the canonical record, or returns None when the row cannot be read at all."""

from __future__ import annotations


def from_csv(row: dict, tenant: str) -> dict | None:
    try:
        return {"tenant": tenant, "supplier": row["VendorNo"], "site": row["Plant"], "country": row["Ctry"], "part": row["Material"], "lead_days": row["LeadTimeDays"], "reported_at": row["ReportDate"]}
    except (KeyError, TypeError):
        return None


def from_json(doc: dict, tenant: str) -> dict | None:
    try:
        part = doc["parts"][0]
        return {"tenant": tenant, "supplier": doc["supplier"]["id"], "site": doc["site"]["name"], "country": doc["site"]["country"], "part": part["number"], "lead_days": part["lead_time"]["days"], "reported_at": doc["as_of"]}
    except (KeyError, IndexError, TypeError):
        return None


def from_edi(line: str, tenant: str) -> dict | None:
    f = str(line).split("*")
    if len(f) != 6:
        return None
    d = f[5]
    date = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 and d.isdigit() else d
    return {"tenant": tenant, "supplier": f[0], "site": f[1], "country": f[2], "part": f[3], "lead_days": f[4], "reported_at": date}


ADAPTERS = {"csv": from_csv, "json": from_json, "edi": from_edi}

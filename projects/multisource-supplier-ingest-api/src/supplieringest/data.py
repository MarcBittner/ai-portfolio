"""Deterministic synthetic supplier feeds in three raw shapes (ERP CSV rows, portal JSON, EDI flat-file lines). All suppliers, plants and parts are invented."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

NOW = datetime(2026, 12, 1, tzinfo=UTC)
COUNTRIES = ["US", "MX", "DE", "CN", "VN", "IN", "MY", "PL"]
NAMES = ["alder", "borealis", "cinder", "dovetail", "ember", "fjord", "garnet", "halcyon", "iris", "juniper", "kestrel", "lumen"]
PARTS = [f"PN-{n}" for n in (1100, 1210, 1325, 1480, 1555, 1620, 1730, 1845, 1990, 2005, 2110, 2230, 2345, 2460, 2575)]
TENANTS = {"northwind-med": "Northwind Medical", "tidewater-auto": "Tidewater Automotive"}


def _supplier(r: random.Random) -> str:
    return f"{r.choice(NAMES)}-{r.choice(NAMES)}-{r.randint(10, 99)}"


def _canon(r: random.Random, tenant: str, supplier: str | None = None) -> dict:
    return {
        "tenant": tenant,
        "supplier": supplier or _supplier(r),
        "site": f"plant-{r.randint(1, 4)}",
        "country": r.choice(COUNTRIES),
        "part": r.choice(PARTS),
        "lead_days": r.randint(4, 120),
        "reported_at": (NOW - timedelta(days=r.randint(1, 300))).date().isoformat(),
    }


def corpus() -> list[dict]:
    r = random.Random(7)
    seen: dict[tuple, dict] = {}
    while len(seen) < 300:
        rec = _canon(r, r.choice(list(TENANTS)))
        seen.setdefault((rec["tenant"], rec["supplier"], rec["site"], rec["part"], rec["reported_at"]), rec)
    return list(seen.values())


def _csv(rec: dict) -> dict:
    return {"VendorNo": rec["supplier"], "Plant": rec["site"], "Ctry": rec["country"], "Material": rec["part"], "LeadTimeDays": str(rec["lead_days"]), "ReportDate": rec["reported_at"]}


def _json(rec: dict) -> dict:
    return {"supplier": {"id": rec["supplier"]}, "site": {"name": rec["site"], "country": rec["country"]}, "parts": [{"number": rec["part"], "lead_time": {"days": rec["lead_days"]}}], "as_of": rec["reported_at"]}


def _edi(rec: dict) -> str:
    return "*".join([rec["supplier"], rec["site"], rec["country"], rec["part"], str(rec["lead_days"]), rec["reported_at"].replace("-", "")])


def feeds() -> dict[str, dict]:
    erp = random.Random(11)
    clean = [_csv(_canon(erp, "northwind-med")) for _ in range(240)]

    r = random.Random(12)
    messy = [_json(_canon(r, "tidewater-auto")) for _ in range(220)]
    for i in range(10, 20):
        messy.append(dict(messy[i]))
    for i in (5, 6, 7, 8):
        messy[i]["site"] = {**messy[i]["site"], "country": "ZZ"}
    for i in (30, 31, 32):
        messy[i]["parts"] = [{"number": messy[i]["parts"][0]["number"], "lead_time": {"days": -3}}]
    del messy[40]["supplier"]
    messy.append({"supplier": {"id": "Bad Name!"}, "site": {"name": "plant-1", "country": "DE"}, "parts": [{"number": "PN-1100", "lead_time": {"days": 9}}], "as_of": "2026-11-02"})

    r = random.Random(13)
    broken = [_edi(_canon(r, "northwind-med")) for _ in range(180)]
    for i in range(0, 60):
        f = broken[i].split("*")
        f[5] = (NOW + timedelta(days=30 + i)).strftime("%Y%m%d")
        broken[i] = "*".join(f)
    for i in range(60, 75):
        f = broken[i].split("*")
        f[5] = "00000000"
        broken[i] = "*".join(f)
    for i in range(75, 90):
        broken[i] = "*".join(broken[i].split("*")[:4])
    for i in range(90, 110):
        f = broken[i].split("*")
        f[4] = "n/a"
        broken[i] = "*".join(f)

    overlap = [_csv(x) for x in corpus() if x["tenant"] == "northwind-med"][:140]
    r = random.Random(14)
    overlap += [_csv(_canon(r, "northwind-med")) for _ in range(12)]
    return {
        "erp-csv-clean": {"title": "ERP purchasing export (CSV), well formed", "format": "csv", "tenant": "northwind-med", "raw": clean},
        "portal-json-messy": {"title": "Supplier portal pull (JSON) with duplicates and bad values", "format": "json", "tenant": "tidewater-auto", "raw": messy},
        "edi-flatfile-broken": {"title": "Partner EDI flat file with broken dates and truncated lines", "format": "edi", "tenant": "northwind-med", "raw": broken},
        "already-have-it": {"title": "A re-export we mostly hold already", "format": "csv", "tenant": "northwind-med", "raw": overlap},
    }

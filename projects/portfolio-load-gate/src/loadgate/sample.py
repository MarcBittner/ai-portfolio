"""Made-up handover files from an invented previous servicer, with faults planted on purpose."""

MONTHS = ["2026-09", "2026-10", "2026-11"]
SITES = [
    ("S01", "Maple Row Carport", "CA", 420.0, 500.0, "2023-04-18", 0.182),
    ("S02", "Cedar Flats Array", "NJ", 1180.0, 0.0, "2022-09-02", 0.141),
    ("S03", "Birch Yard Rooftop", "MA", 265.0, 0.0, "2024-01-15", 0.214),
    ("S04", "Juniper Field", "CA", 2350.0, 1800.0, "2021-11-30", 0.119),
    ("S05", "Alder Depot Rooftop", "NY", 610.0, 250.0, "2023-07-07", 0.167),
    ("S06", "Willow Canopy", "AZ", 880.0, 0.0, "2024-05-21", 0.128),
]
CUSTOMERS = [
    "Harbor Unified Schools (invented)",
    "Pinecrest Cold Storage (invented)",
    "Lakeside Clinic Group (invented)",
    "Foothill Water District (invented)",
    "Northgate Grocers (invented)",
    "Red Mesa Logistics (invented)",
]
FACTOR = {"2026-09": 138, "2026-10": 112, "2026-11": 86}


def _csv(header: str, rows: list[tuple]) -> str:
    return "\n".join([header, *(",".join(str(v) for v in r) for r in rows)]) + "\n"


def files() -> dict:
    sites = [(s[0], s[1], s[2], s[3], s[4], s[5]) for s in SITES]
    sites.append(sites[2])

    contracts = [(f"C{i + 1:02d}", s[0], CUSTOMERS[i], s[6], s[5]) for i, s in enumerate(SITES)]
    contracts.append(("C07", "S09", "Orchard Park Homes (invented)", 0.155, "2025-02-01"))

    meter, invoices = [], []
    for m in MONTHS:
        for i, s in enumerate(SITES):
            kwh = int(s[3] * FACTOR[m] * (1 + (i - 2) * 0.011))
            billed = kwh
            amount = f"{billed * s[6]:.2f}"
            if (s[0], m) == ("S05", "2026-10"):
                billed = kwh + 4200
                amount = f"{billed * s[6]:.2f}"
            if (s[0], m) == ("S02", "2026-11"):
                amount = f"{billed * 0.151:.2f}"
            if (s[0], m) != ("S06", "2026-11"):
                meter.append((s[0], m, kwh))
            if (s[0], m) == ("S01", "2026-10"):
                meter.append((s[0], m, kwh - 3100))
            invoices.append((f"INV-{m[5:]}{i + 1:02d}", f"C{i + 1:02d}", m, billed, amount))
    meter = [(a, b, c * 10 if (a, b) == ("S03", "2026-09") else c) for a, b, c in meter]

    def total(rows, col):
        return round(sum(float(r[col]) for r in rows), 2)

    manifest = {
        "sites": {"rows": len(sites), "total": None},
        "contracts": {"rows": len(contracts), "total": None},
        "meter": {"rows": len(meter), "total": total(meter, 2)},
        "invoices": {"rows": len(invoices) + 1, "total": round(total(invoices, 4) + 1275.40, 2)},
    }
    return {
        "files": {
            "sites": _csv("site_id,site_name,state,kw_dc,battery_kwh,in_service", sites),
            "contracts": _csv("contract_id,site_id,customer_name,price_per_kwh,start_date", contracts),
            "meter": _csv("site_id,month,kwh", meter),
            "invoices": _csv("invoice_id,contract_id,month,kwh_billed,amount_usd", invoices),
        },
        "manifest": manifest,
    }

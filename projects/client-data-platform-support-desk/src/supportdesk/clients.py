"""Four invented clients. Each has yesterday's good extract, today's extract and a control table with one flaw."""
from __future__ import annotations

YESTERDAY = "2026-03-09"
TODAY = "2026-03-10"


def _lines(prefix: str, stores: list[str], base: float) -> list[dict]:
    rows = []
    for i in range(1, 13):
        day = f"2026-03-0{1 + i % 8}"
        rows.append({"order_line_id": f"{prefix}-{i:03d}", "store_id": stores[i % len(stores)], "order_date": day,
                     "modified_at": f"{day} 18:00", "amount": round(base + i * 17.25, 2)})
    return rows


def _new_line(prefix: str, n: int, store: str, amount: float) -> dict:
    return {"order_line_id": f"{prefix}-{n:03d}", "store_id": store, "order_date": TODAY,
            "modified_at": f"{TODAY} 04:00", "amount": amount}


def _control(**flaw) -> dict:
    meta = {"store_columns": ["store_id"], "load_type": "merge", "key_column": "order_line_id",
            "watermark_column": "modified_at", "steps": ["dim_store", "fact_sales"]}
    meta.update(flaw)
    return meta


def _client(cid: str, name: str, platform: str, prefix: str, stores: list[tuple[str, str]], base: float) -> dict:
    ids = [s[0] for s in stores]
    day1 = _lines(prefix, ids, base)
    return {"id": cid, "name": name, "platform": platform, "prefix": prefix, "stores": dict(stores),
            "new_stores": {}, "day1": day1, "day2": [_new_line(prefix, 13, ids[0], base + 140),
                                                     _new_line(prefix, 14, ids[1], base + 95)]}


def build() -> dict[str, dict]:
    grocer = _client("harbor", "Harbor Grocery", "Azure Data Factory + Synapse", "HG",
                     [("S1", "Dockside"), ("S2", "Old Town")], 210.0)
    grocer["day2"] = [{("store_code" if k == "store_id" else k): v for k, v in r.items()} for r in grocer["day2"]]
    grocer["control"] = _control()

    clinics = _client("pinecrest", "Pinecrest Clinics", "Microsoft Fabric + Power BI", "PC",
                      [("C1", "North"), ("C2", "Riverside")], 340.0)
    for i in (2, 5):
        fixed = dict(clinics["day1"][i], amount=round(clinics["day1"][i]["amount"] - 60, 2), modified_at=f"{TODAY} 03:00")
        clinics["day2"].append(fixed)
    clinics["control"] = _control(load_type="append")

    freight = _client("lakeside", "Lakeside Freight", "Azure Databricks", "LF",
                      [("D1", "East Depot"), ("D2", "Port Depot")], 520.0)
    for i in (1, 4, 7):
        fixed = dict(freight["day1"][i], amount=round(freight["day1"][i]["amount"] + 85, 2), modified_at=f"{TODAY} 02:30")
        freight["day2"].append(fixed)
    freight["control"] = _control(watermark_column="order_date")

    retail = _client("copperline", "Copperline Retail", "Azure Databricks + Power BI", "CR",
                     [("R1", "Mill Street"), ("R2", "Airport")], 150.0)
    retail["new_stores"] = {"R3": "Harbor Point"}
    retail["day2"] += [_new_line("CR", 15, "R3", 610.0), _new_line("CR", 16, "R3", 455.5)]
    retail["control"] = _control(steps=["fact_sales", "dim_store"])
    return {c["id"]: c for c in (grocer, clinics, freight, retail)}


TICKETS = [
    {"id": "INC-4101", "client": "copperline", "priority": "P1", "sla_minutes": 240, "age_minutes": 171,
     "report": "Store sales dashboard", "title": "New store is missing from the morning sales dashboard",
     "said": "We opened Harbor Point yesterday and it shows no sales at all. The regional meeting is at noon."},
    {"id": "INC-4102", "client": "harbor", "priority": "P2", "sla_minutes": 480, "age_minutes": 306,
     "report": "Daily revenue report", "title": "Nightly load failed, revenue report still shows yesterday",
     "said": "The daily revenue report has not moved since yesterday. Finance is asking."},
    {"id": "INC-4103", "client": "pinecrest", "priority": "P2", "sla_minutes": 480, "age_minutes": 140,
     "report": "Billing summary", "title": "Billing totals are higher than the billing system",
     "said": "The billing summary is over by a few hundred dollars compared with our system."},
    {"id": "INC-4104", "client": "lakeside", "priority": "P3", "sla_minutes": 1440, "age_minutes": 290,
     "report": "Freight revenue model", "title": "Month-to-date freight revenue does not match finance",
     "said": "Finance adjusted some invoices last night. The model still shows the old amounts."},
]

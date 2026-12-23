"""Invented customers, suppliers, contracts and sample messages."""

from datetime import date, timedelta

from psycopg.types.json import Jsonb

from . import db, pipeline

# The second customer's systems use custom field names. That is configuration, not code.
TENANTS = {
    "harbor": {"name": "Harbor Foods", "api_key": "demo-key-harbor", "overrides": {}},
    "juniper": {"name": "Juniper Labs", "api_key": "demo-key-juniper", "overrides": {
        "p2p": {"line_fields": {"contract_ref": "custom.clm_agreement_id"}},
        "erp": {"fields": {"terms_days": "ZZ_PAY_DAYS"}},
    }},
}

# (supplier name, tax id, p2p number, erp number)
SUPPLIERS = {
    "harbor": [("Northgate Packaging", "TX-48-1102", "SUP-101", "0000700101"),
               ("Ridgeline Cold Storage", "TX-48-2290", "SUP-102", None)],
    "juniper": [("Calder Instruments", "TX-91-3304", "V-9001", "0000900001"),
                ("Meridian Cloud Services", "TX-91-7718", "V-9002", None)],
}

# (ref, supplier index, title, limit, terms, ends in days)
CONTRACTS = {
    "harbor": [("CT-1001", 0, "Packaging supply agreement", 120000, 45, 300),
               ("CT-1002", 0, "Print and label addendum", 30000, 45, 200),
               ("CT-2001", 1, "Cold storage services", 60000, 30, 150),
               ("CT-0007", 1, "Pallet rental (lapsed)", 10000, 30, -40)],
    "juniper": [("AG-501", 0, "Lab equipment master agreement", 200000, 60, 400),
                ("AG-502", 0, "Calibration services", 25000, 60, 250),
                ("AG-610", 1, "Cloud hosting order form", 90000, 30, 330)],
}


def p2p(number, supplier, terms, items, revision=1, contract_field="agreement"):
    lines = []
    for i, (text, total, contract) in enumerate(items, 1):
        line = {"no": i, "text": text, "total": total}
        if contract_field == "agreement":
            line["agreement"] = contract
        else:
            line["custom"] = {"clm_agreement_id": contract}
        lines.append(line)
    return {"po": {"number": number, "revision": revision, "currency": "USD", "payment_terms_days": terms,
                   "supplier": {"id": supplier[2], "name": supplier[0], "tax_id": supplier[1]}, "items": lines}}


def sap_like(number, supplier, terms, items, terms_field="ZBD1T"):
    return {"EBELN": number, "REVNO": 1, "LIFNR": supplier[3] or "0000799999", "NAME1": supplier[0],
            "STCEG": supplier[1], "WAERS": "USD", terms_field: terms,
            "ITEMS": [{"EBELP": i, "TXZ01": t, "NETWR": a, "KONNR": k} for i, (t, a, k) in enumerate(items, 1)]}


def samples(tid: str) -> list[dict]:
    s = SUPPLIERS[tid]
    if tid == "harbor":
        a, b, field, terms_field = ("CT-1001", "CT-1002"), "CT-2001", "agreement", "ZBD1T"
        t1, t2, what = 45, 30, ("Corrugated cartons", "Printed labels", "Freezer space, March")
    else:
        a, b, field, terms_field = ("AG-501", "AG-502"), "AG-610", "custom", "ZZ_PAY_DAYS"
        t1, t2, what = 60, 30, ("Spectrometer", "Annual calibration", "Compute, March")
    return [
        {"id": "clean", "label": "Order on two contracts, everything matches", "source": "p2p",
         "payload": p2p("PO-4001", s[0], t1, [(what[0], 18400, a[0]), (what[1], 3200, a[1])],
                        contract_field=field)},
        {"id": "terms", "label": "Payment terms differ from the contract", "source": "p2p",
         "payload": p2p("PO-4002", s[1], 15, [(what[2], 7500, b)], contract_field=field)},
        {"id": "ceiling", "label": "ERP order that goes over the contract limit", "source": "erp",
         "payload": sap_like("4500012", s[1], t2, [(what[2], 250000, b)], terms_field)},
        {"id": "erp_number", "label": "Same supplier under its ERP number", "source": "erp",
         "payload": sap_like("4500013", s[0], t1, [(what[0], 5100, a[0])], terms_field)},
    ]


def reset() -> None:
    db.migrate()
    today = date.today()
    with db.connect() as c:
        for tid, t in TENANTS.items():
            c.execute("INSERT INTO tenants VALUES (%s,%s,%s,%s)", (tid, t["name"], t["api_key"], Jsonb(t["overrides"])))
            ids = []
            for name, tax, p2p_no, _ in SUPPLIERS[tid]:
                sid = c.execute("INSERT INTO suppliers (tenant_id, name, tax_id) VALUES (%s,%s,%s) RETURNING id",
                                (tid, name, tax)).fetchone()["id"]
                c.execute("INSERT INTO supplier_ids VALUES (%s,'p2p',%s,%s)", (tid, p2p_no, sid))
                ids.append(sid)
            for ref, idx, title, limit, terms, ends in CONTRACTS[tid]:
                c.execute("INSERT INTO contracts VALUES (%s,%s,%s,%s,%s,%s,'USD',%s)",
                          (tid, ref, ids[idx], title, limit, terms, today + timedelta(days=ends)))
    for tid, t in TENANTS.items():
        s = SUPPLIERS[tid]
        first = CONTRACTS[tid][0]
        field = "agreement" if tid == "harbor" else "custom"
        tenant = {"id": tid, "overrides": t["overrides"]}
        pipeline.deliver(tenant, "p2p", p2p("PO-3990", s[0], first[4], [("Opening order", 12000, first[0])],
                                            contract_field=field))

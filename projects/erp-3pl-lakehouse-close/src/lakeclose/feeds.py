"""Invented weekly files from four source systems. No real company, store or product."""

MON = "2026-03-09T06:00:00"
TUE = "2026-03-10T06:00:00"

SKUS = {
    "CITRUS-12": ("Citrus Fizz 12 pack", 24.0),
    "CHERRY-12": ("Cherry Cola 12 pack", 24.0),
    "ROOT-12": ("Root Beer 12 pack", 24.0),
    "GINGER-12": ("Ginger Lime 12 pack", 27.0),
}
CANS_PER_CASE = 12

ERP_CODE = {"CITRUS-12": "FG-1001", "CHERRY-12": "FG-1002", "ROOT-12": "FG-1003", "GINGER-12": "FG-1004"}
WMS_CODE = {"CITRUS-12": "WH-CIT-12", "CHERRY-12": "WH-CHR-12", "ROOT-12": "WH-RTB-12", "GINGER-12": "WH-GNL-12"}
UPC = {"CITRUS-12": "000111000017", "CHERRY-12": "000111000024",
       "ROOT-12": "000111000031", "GINGER-12": "000111000048"}
# The warehouse renamed Ginger Lime and nobody updated the crosswalk.
NEW_WMS_CODE = "WH-GNL-12B"

STORES = [
    ("S01", "Northgate Market", "West"),
    ("S02", "Harbor Grocery", "West"),
    ("S03", "Prairie Foods", "Central"),
    ("S04", "Lakeside Co-op", "Central"),
    ("S05", "Elm Street Market", "East"),
    ("S06", "Bayview Grocers", "East"),
]

ORDERS = [
    ("SO-501", "S01", "CITRUS-12", 40), ("SO-501", "S01", "CHERRY-12", 30),
    ("SO-502", "S02", "ROOT-12", 25), ("SO-502", "S02", "GINGER-12", 20),
    ("SO-503", "S03", "CITRUS-12", 60), ("SO-503", "S03", "ROOT-12", 15),
    ("SO-504", "S04", "CHERRY-12", 35), ("SO-505", "S05", "CITRUS-12", 50),
    ("SO-505", "S05", "CHERRY-12", 45), ("SO-506", "S06", "ROOT-12", 30),
]


def feed_crosswalk():
    rows = []
    for source, codes in (("erp", ERP_CODE), ("wms", WMS_CODE), ("pos", UPC)):
        rows += [{"source": source, "code": c, "sku": s, "updated_at": MON} for s, c in codes.items()]
    return rows


def _erp(order, store, sku, cases, at, op="I"):
    return {"order_no": order, "item_code": ERP_CODE[sku], "store_code": store, "order_date": "2026-03-03",
            "cases": cases, "updated_at": at, "op": op}


def _wms(order, code, cases, at, op="I"):
    return {"shipment_id": "SH-" + order[3:], "wms_code": code, "order_no": order,
            "cases": cases, "updated_at": at, "op": op}


def monday():
    erp = [_erp(o, s, k, c, MON) for o, s, k, c in ORDERS if o != "SO-506"]
    erp.append(_erp("SO-507", "S06", "CITRUS-12", 10, MON))
    wms = []
    for o, _, k, c in ORDERS:
        code = NEW_WMS_CODE if k == "GINGER-12" else WMS_CODE[k]
        short = 48 if (o, k) == ("SO-503", "CITRUS-12") else c
        wms.append(_wms(o, code, short, MON))
    # A pallet count typed as text: quarantined, not guessed.
    wms = [dict(r, cases="3O") if (r["order_no"], r["wms_code"]) == ("SO-501", "WH-CHR-12") else r
           for r in wms]
    pos = []
    sold = [0.82, 0.64, 0.71, 0.55, 0.77, 0.69, 0.58, 0.91, 0.62, 0.48]
    for (o, store, sku, cases), rate in zip(ORDERS, sold):
        pos.append({"store_code": store, "upc": UPC[sku], "week": "2026-W10",
                    "units": int(cases * CANS_PER_CASE * rate), "updated_at": MON, "op": "I"})
    stores = [{"store_code": c, "name": n, "region": r, "effective_from": "2025-01-01", "updated_at": MON}
              for c, n, r in STORES]
    return {"erp": erp, "wms": wms, "pos": pos, "stores": stores}


def tuesday():
    erp = [
        _erp("SO-506", "S06", "ROOT-12", 30, TUE),
        _erp("SO-503", "S03", "CITRUS-12", 48, TUE, "U"),
        _erp("SO-507", "S06", "CITRUS-12", 10, TUE, "D"),
    ]
    wms = [_wms("SO-501", "WH-CHR-12", 30, TUE, "U")]
    stores = [{"store_code": "S04", "name": "Lakeside Co-op", "region": "East",
               "effective_from": "2026-03-09", "updated_at": TUE}]
    return {"erp": erp, "wms": wms, "pos": [], "stores": stores}


BATCHES = {"monday": monday, "tuesday": tuesday}

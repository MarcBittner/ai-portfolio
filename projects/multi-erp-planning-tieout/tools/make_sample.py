"""Writes the invented sample files in src/tieout/data. Run: python tools/make_sample.py"""

import hashlib
import json
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "tieout" / "data"
START, END = date(2026, 6, 29), date(2026, 8, 23)

# sku, description, family, eaches per case, list price in US cents per each
PRODUCTS = [
    ("SPR-LEM-750", "Lemon surface spray 750 ml", "Surface spray", 12, 342),
    ("SPR-PIN-750", "Pine surface spray 750 ml", "Surface spray", 12, 336),
    ("SPR-LEM-5L", "Lemon surface spray refill 5 l", "Surface spray", 4, 1490),
    ("SPR-LEM-650", "Lemon surface spray 650 ml", "Surface spray", 12, 318),
    ("DSH-ORG-500", "Orange dish liquid 500 ml", "Dish liquid", 24, 214),
    ("DSH-CIT-500", "Citrus dish liquid 500 ml", "Dish liquid", 24, 219),
    ("DSH-ORG-1L", "Orange dish liquid 1 l", "Dish liquid", 12, 389),
    ("DSH-SEN-500", "Sensitive dish liquid 500 ml", "Dish liquid", 24, 246),
    ("FLR-WOD-1L", "Wood floor cleaner 1 l", "Floor care", 12, 585),
    ("FLR-TIL-1L", "Tile floor cleaner 1 l", "Floor care", 12, 548),
    ("FLR-WOD-5L", "Wood floor cleaner 5 l", "Floor care", 4, 2260),
    ("FLR-WAX-750", "Floor wax 750 ml", "Floor care", 12, 912),
    ("LND-FRS-2L", "Fresh laundry liquid 2 l", "Laundry", 6, 798),
    ("LND-SEN-2L", "Sensitive laundry liquid 2 l", "Laundry", 6, 846),
    ("LND-FRS-4L", "Fresh laundry liquid 4 l", "Laundry", 4, 1435),
    ("LND-SOF-2L", "Fabric softener 2 l", "Laundry", 6, 612),
]
BY_SKU = {p[0]: p for p in PRODUCTS}
FAMILY_CODES = {"SPR": "Surface spray", "DSH": "Dish liquid", "FLR": "Floor care", "LND": "Laundry"}
CUSTOMERS = [
    ("C-HAL", "Halvern Foods", "Grocery"),
    ("C-BRO", "Brookmarket", "Grocery"),
    ("C-TAL", "Tallow & Fen Stores", "Grocery"),
    ("C-OSW", "Oswin Club", "Club"),
    ("C-PEN", "Pennard Warehouse", "Club"),
    ("C-DUN", "Dunmere Janitorial", "Commercial"),
    ("C-KEL", "Kelbrook Facilities", "Commercial"),
    ("C-RIV", "Rivane Online", "Online"),
]


def gtin(n: int) -> str:
    body = f"0200000{n:05d}0"[:13].rjust(13, "0")
    total = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(body))
    return body + str(-total % 10)


GTIN = {p[0]: gtin(4100 + 7 * i) for i, p in enumerate(PRODUCTS)}

IBMI = {
    "CLN4410": "SPR-PIN-750",
    "CLN4430": "DSH-ORG-500",
    "CLN4431": "DSH-CIT-500",
    "CLN4440": "FLR-WOD-1L",
    "CLN4441": "FLR-TIL-1L",
    "CLN4460": "LND-FRS-2L",
    "CLN4461": "LND-SEN-2L",
    "CLN4462": "LND-FRS-4L",
    "CLN4412": "SPR-LEM-5L",
}
IBMI_NEW = "CLN4475"
SAP = {
    "104410": "SPR-PIN-750",
    "104420": "DSH-ORG-1L",
    "104421": "DSH-SEN-500",
    "104440": "FLR-WOD-1L",
    "104442": "FLR-WOD-5L",
    "104460": "LND-FRS-2L",
    "104463": "LND-SOF-2L",
}
SAP_REUSED = "104431"
JDE = {
    "W-SPR-01": "SPR-LEM-750",
    "W-SPR-02": "SPR-PIN-750",
    "W-SPR-05": "SPR-LEM-5L",
    "W-DSH-01": "DSH-ORG-500",
    "W-DSH-02": "DSH-CIT-500",
    "W-DSH-04": "DSH-SEN-500",
    "W-FLR-01": "FLR-WOD-1L",
    "W-FLR-02": "FLR-TIL-1L",
    "W-LND-01": "LND-FRS-2L",
    "W-LND-02": "LND-SEN-2L",
    "W-LND-04": "LND-SOF-2L",
}
JDE_NEW = "W-FLR-09"
CUST_IDS = {
    "ibmi": {"0010423": "C-HAL", "0010424": "C-HAL", "0010511": "C-BRO", "0010602": "C-OSW", "0010733": "C-DUN"},
    "sap": {"0000200110": "C-TAL", "0000200125": "C-HAL", "0000200140": "C-PEN", "0000200171": "C-KEL"},
    "jde": {"40110": "C-BRO", "40122": "C-OSW", "40135": "C-RIV", "40160": "C-KEL", "40177": "C-DUN"},
}


def sap_item(n: str) -> str:
    return n.rjust(18, "0")


def days() -> list[date]:
    n = (END - START).days + 1
    return [d for d in (START + timedelta(i) for i in range(n)) if d.weekday() < 5]


def trailing(n: int, decimals: bool) -> str:
    s = f"{abs(n) // 100:,}.{abs(n) % 100:02d}" if decimals else str(abs(n))
    return s + ("-" if n < 0 else " ")


def ibmi_file(rng: random.Random) -> tuple[str, dict]:
    rows = []
    items = {**IBMI, IBMI_NEW: "SPR-LEM-750"}
    order = 884100
    for item, sku in items.items():
        for d in sorted(rng.sample(days(), 9 if item == IBMI_NEW else 17)):
            order += rng.randint(1, 9)
            pack, price = BY_SKU[sku][3], BY_SKU[sku][4]
            cases = rng.randint(6, 40) * (4 if item == IBMI_NEW else 6)
            if rng.random() < 0.05:
                cases = -rng.randint(1, 8)
            amt = round(cases * pack * price * rng.uniform(0.93, 1.03))
            rows.append((item, rng.choice(list(CUST_IDS["ibmi"])), d, order, cases, amt))
    for d in sorted(rng.sample(days(), 6)):
        order += rng.randint(1, 9)
        rows.append(("FRT-CHG", rng.choice(list(CUST_IDS["ibmi"])), d, order, 1, rng.randint(9000, 38000)))
    lines, page = [], 0
    for i, (item, ship, d, o, q, a) in enumerate(rows):
        if i % 40 == 0:
            page += 1
            lines += [
                f" SLS420R        SHIPMENT HISTORY BY ITEM        RUN 08/24/26   PAGE {page:4d}",
                " ITEM NUMBER      SHIP-TO  SHIPPED  ORDER      QTY-CS         EXT-AMT",
            ]
        lines.append(
            f" {item:<16} {ship}  1{d:%y%m%d}  {o:07d} {trailing(q, False):>9} {trailing(a, True):>15}".rstrip()
        )
    qty, amt = sum(r[4] for r in rows), sum(r[5] for r in rows)
    lines.append(
        f" *** FINAL TOTAL ***   LINES {len(rows)}   QTY {trailing(qty, False)}  AMT {trailing(amt, True)}".rstrip()
    )
    return "\n".join(lines) + "\n", {"rows": len(rows), "qty": qty, "amount": amt}


def sap_file(rng: random.Random) -> tuple[str, dict]:
    lines, qty, amt, n = ["VBELN|POSNR|VBTYP|FKDAT|KUNAG|MATNR|FKIMG|VRKME|NETWR|WAERK"], 0, 0, 0
    docs = 90030100
    plan = [(k, v) for k, v in SAP.items()] + [(SAP_REUSED, "")]
    for item, sku in plan:
        for d in sorted(rng.sample(days(), 15 if item != "104420" else 11)):
            docs += rng.randint(1, 7)
            real = sku or ("SPR-LEM-750" if d < date(2026, 7, 13) else "SPR-LEM-650")
            pack, price = BY_SKU[real][3], BY_SKU[real][4]
            cust = rng.choice(list(CUST_IDS["sap"]))
            kind = "M"
            unit, q, eaches = "KAR", rng.randint(5, 36) * 5, pack
            if rng.random() < 0.25 and item != "104420":
                unit, q, eaches = "ST", rng.randint(10, 90) * 6, 1
            r = rng.random()
            if r < 0.05:
                kind, q = "O", rng.randint(1, 12)
            cents = round(q * eaches * price / 0.73 * rng.uniform(0.94, 1.03))
            sign = -1 if kind in "NO" else 1
            lines.append(
                f"{docs}|000010|{kind}|{d:%Y%m%d}|{cust}|{sap_item(item)}|{q}.000|{unit}|"
                f"{cents // 100}.{cents % 100:02d}|CAD"
            )
            n, qty, amt = n + 1, qty + sign * q, amt + sign * cents
    for d, item, q in ((date(2026, 7, 9), "104460", 22), (date(2026, 8, 6), "104410", 31)):
        docs += 3
        cents = round(q * BY_SKU[SAP[item]][3] * BY_SKU[SAP[item]][4] / 0.73)
        lines.append(
            f"{docs}|000010|M|{d:%Y%m%d}|0000200198|{sap_item(item)}|{q}.000|KAR|{cents // 100}.{cents % 100:02d}|CAD"
        )
        n, qty, amt = n + 1, qty + q, amt + cents
    return "\n".join(lines) + "\n", {"rows": n, "qty": qty, "amount": amt}


def jde_files(rng: random.Random) -> tuple[str, dict, str, dict]:
    fam_of = {v: k for k, v in FAMILY_CODES.items()}
    sells = {
        "40110": ["SPR", "DSH", "FLR", "LND"],
        "40122": ["SPR", "DSH", "LND"],
        "40135": ["SPR", "DSH", "LND"],
        "40160": ["SPR", "FLR"],
        "40177": ["SPR", "DSH", "FLR"],
    }
    mix = ["LITM,AN8,SOQS,AEXP"]
    mq = ma = mn = 0
    avg: dict[tuple[str, str], float] = {}
    for cust, fams in sells.items():
        for fam in fams:
            u = a = 0
            for item, sku in {**JDE, JDE_NEW: "FLR-WAX-750"}.items():
                if fam_of[BY_SKU[sku][2]] != fam or (item == JDE_NEW and cust == "40110"):
                    continue
                if rng.random() < 0.12 and item != JDE_NEW:
                    continue
                q = rng.randint(900, 9000)
                c = round(q * BY_SKU[sku][4] * rng.uniform(0.95, 1.0))
                mix.append(f"{item},{cust},{q},{c}")
                mq, ma, mn, u, a = mq + q, ma + c, mn + 1, u + q, a + c
            if u:
                avg[cust, fam] = a / u
    out = ["FY,PN,SRP1,AN8,SOQS,AEXP"]
    qty = amt = n = 0
    for pn in (7, 8):
        for (cust, fam), price in avg.items():
            q = rng.randint(2600, 7400)
            if fam == "FLR" and cust != "40110":
                q = rng.randint(1700, 2900)
            c = round(q * price * rng.uniform(0.97, 1.03))
            out.append(f"26,{pn},{fam},{cust},{q},{c}")
            qty, amt, n = qty + q, amt + c, n + 1
        q = rng.randint(620, 980)
        c = round(q * 730 * rng.uniform(0.97, 1.03))
        out.append(f"26,{pn},LND,40177,{q},{c}")
        qty, amt, n = qty + q, amt + c, n + 1
    out.append("26,8,DSH,40122,-37,-8161")
    qty, amt, n = qty - 37, amt - 8161, n + 1
    return (
        "\n".join(out) + "\n",
        {"rows": n, "qty": qty, "amount": amt},
        "\n".join(mix) + "\n",
        {"rows": mn, "qty": mq, "amount": ma},
    )


def masters() -> dict:
    im, ix = [], []

    def item(source, code, descr, sku, unit, eaches, fam=None, mapped=True, frm="2020-01-01", to="9999-12-31"):
        im.append(
            {
                "source": source,
                "item": code,
                "descr": descr,
                "gtin": GTIN.get(sku, ""),
                "unit": unit,
                "eaches": eaches,
                "family_code": fam,
            }
        )
        if mapped:
            ix.append({"source": source, "item": code, "sku": sku, "valid_from": frm, "valid_to": to})

    short = {
        "SPR-PIN-750": "SPRAY PINE 750ML 12CT",
        "SPR-LEM-750": "SPRAY LEMON 750ML 12CT",
        "SPR-LEM-5L": "SPRAY LEMON REFILL 5L 4CT",
    }
    for code, sku in IBMI.items():
        item("ibmi", code, short.get(sku, BY_SKU[sku][1].upper()), sku, "CS", BY_SKU[sku][3])
    item("ibmi", IBMI_NEW, "SPRAY LEMON 750ML 12CT", "SPR-LEM-750", "CS", 12, mapped=False)
    item("ibmi", "FRT-CHG", "FREIGHT CHARGE", "", "CS", 1, mapped=False)
    for code, sku in SAP.items():
        wrong = 24 if code == "104420" else BY_SKU[sku][3]
        item("sap", sap_item(code), BY_SKU[sku][1], sku, "KAR", wrong)
        im.append({**im[-1], "unit": "ST", "eaches": 1})
    item("sap", sap_item(SAP_REUSED), "Lemon surface spray", "SPR-LEM-650", "KAR", 12, frm="2026-07-13")
    im.append({**im[-1], "unit": "ST", "eaches": 1})
    ix.append(
        {
            "source": "sap",
            "item": sap_item(SAP_REUSED),
            "sku": "SPR-LEM-750",
            "valid_from": "2020-01-01",
            "valid_to": "2026-07-12",
        }
    )
    fam_of = {v: k for k, v in FAMILY_CODES.items()}
    for code, sku in JDE.items():
        item("jde", code, BY_SKU[sku][1], sku, "EA", 1, fam_of[BY_SKU[sku][2]])
    item("jde", JDE_NEW, "Wax, floor, 750 ml bottle", "FLR-WAX-750", "EA", 1, "FLR", mapped=False)
    names = {
        ("ibmi", "0010423"): "HALVERN FOODS DC NORTH",
        ("ibmi", "0010424"): "HALVERN FOODS DC LAKE",
        ("sap", "0000200125"): "Halvern Foods Canada",
    }
    cx = [
        {"source": s, "customer": c, "key": k, "name": names.get((s, c), dict((x[0], x[1]) for x in CUSTOMERS)[k])}
        for s, m in CUST_IDS.items()
        for c, k in m.items()
    ]
    return {
        "products": [
            {"sku": s, "descr": d, "family": f, "case_pack": c, "price_cents": p, "gtin": GTIN[s]}
            for s, d, f, c, p in PRODUCTS
        ],
        "customers": [{"key": k, "name": n, "channel": c} for k, n, c in CUSTOMERS],
        "families": [{"code": k, "family": v} for k, v in FAMILY_CODES.items()],
        "item_master": im,
        "item_crosswalk": ix,
        "customer_crosswalk": cx,
        "unmapped_customer_names": [{"source": "sap", "customer": "0000200198", "name": "Rivane Online Canada"}],
        "fx": [{"currency": "USD", "rate_e4": 10000}, {"currency": "CAD", "rate_e4": 7300}],
    }


def main() -> None:
    rng = random.Random(4451)
    OUT.mkdir(parents=True, exist_ok=True)
    files = {"ibmi": ("SLS420R_P07P08.txt", *ibmi_file(rng)), "sap": ("VBRK_VBRP_P07P08.txt", *sap_file(rng))}
    a, am, b, bm = jde_files(rng)
    files["jde"] = ("F42119_FAMILY_P07P08.csv", a, am)
    files["jde_mix"] = ("F42119_ITEM_P04P06.csv", b, bm)
    manifest = {}
    for key, (name, text, m) in files.items():
        (OUT / name).write_text(text, newline="\n")
        manifest[key] = {"file": name, **m, "sha256": hashlib.sha256(text.encode()).hexdigest()}
    (OUT / "manifests.json").write_text(json.dumps(manifest, indent=1) + "\n")
    (OUT / "masters.json").write_text(json.dumps(masters(), indent=1) + "\n")


if __name__ == "__main__":
    main()

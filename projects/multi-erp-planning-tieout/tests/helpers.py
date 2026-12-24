"""A small invented world whose answers were worked out on paper."""

import hashlib

from tieout.landing import Manifest, land
from tieout.models import State
from tieout.pipeline import compute

PRODUCTS = [
    {"sku": "A", "descr": "Alpha soap 1 l", "family": "Soap", "case_pack": 12, "price_cents": 100, "gtin": "1"},
    {"sku": "B", "descr": "Beta soap 5 l", "family": "Soap", "case_pack": 4, "price_cents": 400, "gtin": "2"},
    {"sku": "C", "descr": "Gamma soap 2 l", "family": "Soap", "case_pack": 6, "price_cents": 200, "gtin": "3"},
]


def im(source, item, unit, eaches, fam=None, descr="", gtin=""):
    return {
        "source": source,
        "item": item,
        "descr": descr,
        "gtin": gtin,
        "unit": unit,
        "eaches": eaches,
        "family_code": fam,
    }


def ix(source, item, sku, frm="2020-01-01", to="9999-12-31"):
    return {"source": source, "item": item, "sku": sku, "valid_from": frm, "valid_to": to}


def world() -> dict:
    return {
        "products": [dict(p) for p in PRODUCTS],
        "customers": [
            {"key": "C1", "name": "One Stores", "channel": "Grocery"},
            {"key": "C2", "name": "Two Stores", "channel": "Grocery"},
            {"key": "C3", "name": "Three Depot", "channel": "Club"},
        ],
        "families": [{"code": "SOP", "family": "Soap"}],
        "item_master": [
            im("sap", "S-A", "KAR", 12),
            im("sap", "S-A", "ST", 1),
            im("sap", "S-B", "KAR", 4),
            im("jde", "J-A", "EA", 1, "SOP"),
            im("jde", "J-B", "EA", 1, "SOP"),
            im("jde", "J-C", "EA", 1, "SOP"),
        ],
        "item_crosswalk": [
            ix("sap", "S-A", "A"),
            ix("sap", "S-B", "B"),
            ix("jde", "J-A", "A"),
            ix("jde", "J-B", "B"),
            ix("jde", "J-C", "C"),
        ],
        "customer_crosswalk": [
            {"source": "sap", "customer": "9001", "key": "C1", "name": "One"},
            {"source": "jde", "customer": "401", "key": "C1", "name": "One"},
            {"source": "jde", "customer": "402", "key": "C2", "name": "Two"},
            {"source": "jde", "customer": "403", "key": "C3", "name": "Three"},
        ],
        "unmapped_customer_names": [],
        "fx": [{"currency": "USD", "rate_e4": 10000}, {"currency": "CAD", "rate_e4": 7300}],
    }


SAP_HEAD = "VBELN|POSNR|VBTYP|FKDAT|KUNAG|MATNR|FKIMG|VRKME|NETWR|WAERK"
JDE_HEAD = "FY,PN,SRP1,AN8,SOQS,AEXP"
MIX_HEAD = "LITM,AN8,SOQS,AEXP"


def sap(*rows):
    return "\n".join([SAP_HEAD, *rows]) + "\n"


def jde(*rows):
    return "\n".join([JDE_HEAD, *rows]) + "\n"


def mix(*rows):
    return "\n".join([MIX_HEAD, *rows]) + "\n"


def manifest(rows, qty, amount, text=None):
    sha = hashlib.sha256(text.encode()).hexdigest() if text else ""
    return Manifest(rows=rows, qty=qty, amount=amount, sha256=sha)


def run(texts: dict, state: State | None = None, masters: dict | None = None):
    masters = masters or world()
    landed = {}
    for source, (text, rows, qty, amount) in texts.items():
        got = land(source, text, manifest(rows, qty, amount), masters)
        assert got.ok, got.checks
        landed[source] = got
    return compute(landed, masters, state or State())


def cells(result, **want):
    return [g for g in result.gold if all(g[k] == v for k, v in want.items())]

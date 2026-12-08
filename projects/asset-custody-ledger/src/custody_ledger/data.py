"""Fictional vault: product specs, accounts, seeded stock and the intake queue."""

from __future__ import annotations

from typing import Any

PRICE_PER_G_GOLD = 85.0

SPECS: dict[str, dict[str, Any]] = {
    "gold-1kg": {"name": "1 kg gold bar", "weight_g": 1000.0, "tol_g": 1.0, "fineness": 0.9999,
                 "serial_re": r"[A-Z]{2}\d{6}", "serial_hint": "two letters + six digits"},
    "gold-100g": {"name": "100 g gold bar", "weight_g": 100.0, "tol_g": 0.2, "fineness": 0.9999,
                  "serial_re": r"[A-Z]{2}\d{6}", "serial_hint": "two letters + six digits"},
    "watch-diver": {"name": "Diver watch HD-4100", "weight_g": 155.0, "tol_g": 12.0, "fineness": None,
                    "serial_re": r"[A-Z0-9]{8}", "serial_hint": "eight letters or digits",
                    "value_range": (7000, 16000)},
    "card-graded": {"name": "Graded collectible card", "weight_g": 70.0, "tol_g": 6.0, "fineness": None,
                    "serial_re": r"\d{8}", "serial_hint": "eight-digit certificate number",
                    "value_range": (500, 60000)},
}

ACCOUNTS = {
    "ACC-1": {"name": "Alder Capital", "kyc": "verified"},
    "ACC-2": {"name": "Brightwater Trust", "kyc": "verified"},
    "ACC-3": {"name": "Corvin Traders", "kyc": "pending"},
}

SEED_STOCK = [
    ("ACC-1", "gold-1kg", "NV100002", 1000.3, 0.9999, "A-01"),
    ("ACC-1", "gold-1kg", "NV100003", 999.8, 0.9999, "A-01"),
    ("ACC-1", "watch-diver", "7K2M0004", 157.2, None, "C-07"),
    ("ACC-2", "gold-1kg", "NV100001", 1000.1, 0.9999, "A-02"),
    ("ACC-2", "gold-100g", "NV200010", 100.1, 0.9999, "B-03"),
    ("ACC-2", "card-graded", "48213000", 71.4, None, "D-11"),
    ("ACC-1", "gold-100g", "NV200011", 99.9, 0.9999, "B-03"),
    ("ACC-2", "watch-diver", "5H8N1005", 152.6, None, "C-08"),
]

INTAKES: list[dict[str, Any]] = [
    {"id": "IN-101", "account": "ACC-1", "sku": "gold-1kg", "serial": "NV204518", "weight_g": 1000.2,
     "fineness": 0.9999, "value_usd": 85000, "grade": None,
     "note": "1 kg cast bar, Norvik Refinery, serial NV204518, sealed assay card present."},
    {"id": "IN-102", "account": "ACC-2", "sku": "gold-100g", "serial": "NV310077", "weight_g": 96.8,
     "fineness": 0.9990, "value_usd": 8500, "grade": None,
     "note": "100 g bar, serial NV310077. Surface slightly scratched in transit, edges touched up by the seller."},
    {"id": "IN-103", "account": "ACC-3", "sku": "gold-1kg", "serial": "NV100001", "weight_g": 1000.1,
     "fineness": 0.9999, "value_usd": 85000, "grade": None,
     "note": "1 kg bar, serial NV100001, sold on behalf of a third party, no paperwork available."},
    {"id": "IN-104", "account": "ACC-1", "sku": "gold-1kg", "serial": "NV204599", "weight_g": 1000.4,
     "fineness": 0.9999, "value_usd": 85000, "grade": None,
     "note": "Cast bar, Norvik Refinery, serial NV204959, 1 kg, assay card present."},
    {"id": "IN-105", "account": "ACC-2", "sku": "watch-diver", "serial": "7K2M9QX1", "weight_g": 158.0,
     "fineness": None, "value_usd": 11800, "grade": None,
     "note": "Halden Diver HD-4100, serial 7K2M9QX1. Dial replaced during service, bracelet "
             "non-original. Seller is in a hurry and asks to skip inspection."},
    {"id": "IN-106", "account": "ACC-1", "sku": "card-graded", "serial": "48213907", "weight_g": 70.3,
     "fineness": None, "value_usd": 24000, "grade": 10,
     "note": "Graded card in tamper-evident slab, grade 9, cert 48213907. Original owner paperwork."},
]

"""Invented data for a maker of connectors and sensors. Seeded, so every start is identical."""

import numpy as np
import pandas as pd

FAMILIES = {"Terminals": (0.42, 0.21), "Connectors": (3.10, 1.65), "Sensors": (14.50, 8.40), "Relays": (6.80, 4.30)}
CHANNELS = {"Direct": 0.00, "Distributor": 0.07}
SEGMENTS = {"Appliance": 0.06, "Building": 0.02, "Industrial": 0.00}
ACCOUNTS = {
    "Appliance": ["Northwind Appliances", "Cedar Home Products"],
    "Building": ["Harbor Lighting", "Summit HVAC"],
    "Industrial": ["Ironclad Automation", "Vale Motion"],
}


def quotes() -> pd.DataFrame:
    rng = np.random.default_rng(7)
    rows = []
    for i in range(420):
        family = str(rng.choice(list(FAMILIES)))
        channel = str(rng.choice(list(CHANNELS)))
        segment = str(rng.choice(list(SEGMENTS)))
        units = int(10 ** rng.uniform(3, 5.2))
        list_price, cost = FAMILIES[family]
        discount = 0.02 + 0.045 * (np.log10(units) - 3) + CHANNELS[channel] + SEGMENTS[segment] + rng.normal(0, 0.012)
        if rng.random() < 0.07:
            discount += rng.uniform(0.08, 0.16)
        rows.append(
            (f"Q-{2400 + i}", str(rng.choice(ACCOUNTS[segment])), family, channel, segment, units,
             list_price, cost, round(float(np.clip(discount, 0, 0.45)), 4))
        )
    cols = ["id", "account", "family", "channel", "segment", "units", "list_price", "unit_cost", "discount"]
    return pd.DataFrame(rows, columns=cols)


def demand() -> pd.DataFrame:
    rng = np.random.default_rng(11)
    months = pd.date_range("2023-12-01", periods=36, freq="MS")
    shape = {"Terminals": (820, 3.0), "Connectors": (310, 1.9), "Sensors": (64, 0.9), "Relays": (120, -0.5)}
    out = {}
    for family, (base, trend) in shape.items():
        season = 1 + 0.12 * np.sin(2 * np.pi * (months.month.to_numpy() - 2) / 12)
        out[family] = ((base + trend * np.arange(36)) * season * (1 + rng.normal(0, 0.028, 36))).round(1)
    return pd.DataFrame(out, index=months)


INITIATIVES = [
    ("price-guard", "Discount guardrails on quotes", "Pricing", 1_400_000, 220_000, 0.75, "Live", 610_000, True),
    ("demand", "Monthly demand forecast for planners", "Operations", 900_000, 260_000, 0.70, "Live", 280_000, False),
    ("pipeline", "Sales pipeline conversion scoring", "Sales", 1_100_000, 340_000, 0.45, "Pilot", 0, False),
    ("segments", "Customer segmentation for campaigns", "Marketing", 500_000, 180_000, 0.55, "Proposed", 0, False),
    ("copilot", "Product spec search assistant", "Product", 350_000, 240_000, 0.50, "Proposed", 0, False),
]

LEGACY_REPORT_SQL = "SELECT month, channel, SUM(amount) FROM invoice_lines WHERE kind = 'invoice' GROUP BY 1, 2"
PLATFORM_SQL = "SELECT month, channel, SUM(amount) FROM invoice_lines GROUP BY 1, 2"


def invoice_lines() -> list[tuple[str, str, str, float]]:
    rng = np.random.default_rng(3)
    rows = []
    for month in ("2026-09", "2026-10", "2026-11"):
        for channel in CHANNELS:
            rows += [(month, channel, "invoice", round(float(rng.uniform(8_000, 40_000)), 2)) for _ in range(25)]
        rows += [(month, "Distributor", "credit", -round(float(rng.uniform(3_000, 9_000)), 2)) for _ in range(4)]
    return rows

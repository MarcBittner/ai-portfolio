"""Seeded sales table for a made-up beverage and snacks company. Same data on every start."""
import random
import sqlite3

REGIONS = ["West", "East", "Central", "South"]
CATEGORIES = ["Beverages", "Snacks", "Dairy", "Frozen"]
CHANNELS = ["Grocery", "Online", "Club"]
QUARTERS = ["Q1", "Q2", "Q3", "Q4"]

BASE = {"Beverages": 9.0, "Snacks": 6.5, "Dairy": 5.0, "Frozen": 12.0}
MARGIN = {"Beverages": 0.38, "Snacks": 0.46, "Dairy": 0.22, "Frozen": 0.31}
REGION_SIZE = {"West": 1.3, "East": 1.15, "Central": 0.8, "South": 0.95}
CHANNEL_SIZE = {"Grocery": 1.0, "Online": 0.55, "Club": 0.7}


def build() -> sqlite3.Connection:
    rnd = random.Random(7)
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.execute(
        "CREATE TABLE sales (region TEXT, category TEXT, channel TEXT, month INTEGER, quarter TEXT,"
        " units INTEGER, revenue REAL, cost REAL)"
    )
    rows = []
    for region in REGIONS:
        for cat in CATEGORIES:
            for ch in CHANNELS:
                for month in range(1, 13):
                    season = 1 + 0.25 * (1 if month in (6, 7, 8) and cat == "Beverages" else 0)
                    season += 0.3 if month in (11, 12) and cat == "Frozen" else 0
                    growth = 1 + 0.015 * month + (0.18 if ch == "Online" and month > 6 else 0)
                    units = int(2000 * REGION_SIZE[region] * CHANNEL_SIZE[ch] * season * growth * rnd.uniform(0.9, 1.1))
                    price = BASE[cat] * rnd.uniform(0.97, 1.03)
                    revenue = round(units * price, 2)
                    cost = round(revenue * (1 - MARGIN[cat] + rnd.uniform(-0.02, 0.02)), 2)
                    rows.append((region, cat, ch, month, f"Q{(month - 1) // 3 + 1}", units, revenue, cost))
    con.executemany("INSERT INTO sales VALUES (?,?,?,?,?,?,?,?)", rows)
    con.commit()
    return con

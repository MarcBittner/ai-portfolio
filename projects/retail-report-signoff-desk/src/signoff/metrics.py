"""The glossary: one definition and one certified query per metric, plus the queries dashboards were built with."""

from __future__ import annotations

GLOSSARY = {
    "shipped_sales": {
        "name": "Shipped sales",
        "definition": "Dollar value of goods the retailer shipped to shoppers. Orders not yet shipped do not count.",
        "owner": "Head of data",
        "certified": "SELECT sum(shipped_sales) FROM certified_sales WHERE brand=? AND retailer=?",
    },
    "ad_spend": {
        "name": "Retail media spend",
        "definition": "What the ads cost. Each day and campaign counts once, from the newest file.",
        "owner": "Head of data",
        "certified": "SELECT sum(spend) FROM certified_media WHERE brand=? AND retailer=?",
    },
}

DASHBOARD = {
    "shipped_sales": "SELECT sum(shipped_sales) FROM raw_sales WHERE brand=? AND retailer=?",
    "ad_spend": "SELECT sum(spend) FROM raw_media WHERE brand=? AND retailer=?",
}

# Tiles an analyst wrote their own SQL for.
OVERRIDES = {
    ("Northfield Snacks", "Amazon", "shipped_sales"):
        "SELECT sum(ordered_sales) FROM raw_sales WHERE brand=? AND retailer=?",
}

TOLERANCE = 0.001

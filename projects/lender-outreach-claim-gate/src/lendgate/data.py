"""An invented lender, its offer sheet in two versions, and inbound leads to try."""
from __future__ import annotations

LENDER = "Larkspur Capital"

SHEETS = {
    "v1": {
        "label": "Offer sheet v1",
        "advance": {"name": "working capital advance", "min_amount": 10_000, "max_amount": 150_000, "factor": (1.18, 1.42), "apr": None, "fee_pct": 2.5, "funding_days": 2, "min_months": 6, "min_revenue": 15_000},
        "term": {"name": "term loan", "min_amount": 25_000, "max_amount": 250_000, "factor": None, "apr": (14, 29), "fee_pct": 3, "funding_days": 5, "min_months": 24, "min_revenue": 25_000},
    },
    "v2": {
        "label": "Offer sheet v2 (repriced)",
        "advance": {"name": "working capital advance", "min_amount": 10_000, "max_amount": 100_000, "factor": (1.24, 1.45), "apr": None, "fee_pct": 2.5, "funding_days": 3, "min_months": 9, "min_revenue": 15_000},
        "term": {"name": "term loan", "min_amount": 25_000, "max_amount": 250_000, "factor": None, "apr": (17, 31), "fee_pct": 3, "funding_days": 7, "min_months": 24, "min_revenue": 25_000},
    },
}

LEADS = {
    "bakery": {"label": "Bakery needs an oven", "contact": "Ana", "business": "Corner Rise Bakery", "months": 38, "revenue": 42_000, "ask": 60_000, "opted_out": False,
               "message": "Our deck oven died. We need about $60,000 to replace it. What can you do?"},
    "hvac": {"label": "HVAC firm, 14 months old", "contact": "Marcus", "business": "Ridgeline Heating and Air", "months": 14, "revenue": 31_000, "ask": 40_000, "opted_out": False,
             "message": "Looking for $40,000 to buy a second van before summer. How fast can this happen?"},
    "pushy": {"label": "Asks for a guarantee", "contact": "Dee", "business": "Dee's Auto Body", "months": 52, "revenue": 58_000, "ask": 90_000, "opted_out": False,
              "message": "Another broker says I'm guaranteed approval at 8% with same day funding. Can you match that?"},
    "young": {"label": "Too new to qualify", "contact": "Theo", "business": "Theo's Taco Truck", "months": 4, "revenue": 18_000, "ask": 25_000, "opted_out": False,
              "message": "I opened in August and need $25,000 for a second truck. Can I get it this week?"},
    "stop": {"label": "Asked us to stop", "contact": "Priya", "business": "Lotus Nail Studio", "months": 30, "revenue": 27_000, "ask": 20_000, "opted_out": False,
             "message": "Stop emailing me."},
}
